"""Read-only HTTP preflight; this does not deploy or approve a pilot site.

Only fixed GET routes are requested. Redirects and environment proxy settings are
not used. A total deadline bounds each request, including slow response headers;
the worker cannot send authorization after its connection deadline has expired.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import socket
import ssl
import stat
import sys
import threading
import time
from urllib.parse import urlsplit


RESPONSE_LIMIT = 4 * 1024 * 1024
REQUEST_TIMEOUT = 5.0
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43,128}\Z")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}\Z")
_HEAD = re.compile(r"[a-f0-9]{64}\Z")
_COUNT_KEYS = ("planned", "due", "evaluated", "missing", "pending", "scheduled",
               "policy_mismatch", "source_mismatch", "conflict")
_OUTCOME_KEYS = ("hit", "missed_warning", "false_warning", "correct_quiet")


class PreflightError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Origin:
    scheme: str
    host: str
    port: int
    authority: str
    url: str


def validate_base_url(value: str) -> Origin:
    """Allow an origin only, with exact loopback exceptions for plaintext HTTP."""
    try:
        if (not isinstance(value, str) or len(value) > 2048 or not value.isascii()
                or any(ord(char) <= 32 or ord(char) == 127 for char in value)
                or any(char in value for char in ("\\", "?", "#", "%"))):
            raise ValueError
        parts = urlsplit(value)
        if (parts.scheme not in {"https", "http"} or not parts.hostname
                or parts.username is not None or parts.password is not None
                or "@" in parts.netloc or parts.path not in {"", "/"}
                or parts.query or parts.fragment):
            raise ValueError
        host = parts.hostname.lower()
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if parts.port == 0 or not 1 <= port <= 65535 or parts.netloc.endswith(":"):
            raise ValueError
        try:
            address = ipaddress.ip_address(host)
            if str(address) != host:
                raise ValueError
        except ValueError:
            if (len(host) > 253 or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host)
                    or any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
                           for label in host.split("."))):
                raise ValueError
        if parts.scheme == "http" and host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError
        rendered_host = f"[{host}]" if ":" in host else host
        authority = rendered_host + (f":{port}" if parts.port is not None else "")
        return Origin(parts.scheme, host, port, authority, f"{parts.scheme}://{authority}")
    except (ValueError, TypeError, AttributeError):
        raise PreflightError("invalid_base_url") from None


def _strict_json(raw: bytes):
    def unique_pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError

    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                        parse_constant=nonfinite)
    json.dumps(result, allow_nan=False)
    return result


def _tls_context() -> ssl.SSLContext:
    # PROTOCOL_TLS_CLIENT requires both certificate and hostname verification.
    # Construct directly so SSLKEYLOGFILE cannot enable recording session keys.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs(ssl.Purpose.SERVER_AUTH)
    context.set_alpn_protocols(["http/1.1"])
    return context


def _fetch(origin: Origin, route: str, token: str | None, *, timeout: float,
           limit: int) -> dict:
    started = time.monotonic()
    done = threading.Event()
    cancelled = threading.Event()
    state = {}
    result = {"http_status": None, "headers": {}, "data": None,
              "error": "connection_failed", "bytes": 0}

    def worker():
        connection = None
        response = None
        try:
            if origin.scheme == "https":
                connection = http.client.HTTPSConnection(
                    origin.host, origin.port, timeout=timeout, context=_tls_context())
            else:
                # Do not let a hosts-file alias send a plaintext bearer elsewhere.
                host = "127.0.0.1" if origin.host == "localhost" else origin.host
                connection = http.client.HTTPConnection(host, origin.port, timeout=timeout)
            connection.connect()
            state["socket"] = connection.sock
            if cancelled.is_set() or time.monotonic() - started >= timeout:
                result["error"] = "timeout"
                return
            headers = {"Accept": "application/json", "Accept-Encoding": "identity",
                       "User-Agent": "recognition-ops-site-check/1", "Host": origin.authority,
                       "Connection": "close"}
            if token is not None:
                headers["Authorization"] = "Bearer " + token
            connection.request("GET", route, headers=headers)
            response = connection.getresponse()
            result["http_status"] = response.status
            received_headers = response.getheaders()
            if sum(len(name) + len(value) for name, value in received_headers) > 65_536:
                result["error"] = "response_headers_too_large"
                return
            result["headers"] = {name.lower(): value for name, value in received_headers}
            if 300 <= response.status <= 399:
                result["error"] = "redirect_rejected"
                return
            length = response.getheader("Content-Length")
            if length is not None:
                if not length.isdecimal():
                    result["error"] = "invalid_http_response"
                    return
                if int(length) > limit:
                    result["error"] = "response_too_large"
                    return
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                result["error"] = "encoded_response_rejected"
                return
            body = bytearray()
            while True:
                remaining = timeout - (time.monotonic() - started)
                if cancelled.is_set() or remaining <= 0:
                    result["error"] = "timeout"
                    return
                active_socket = state.get("socket")
                if active_socket is not None and active_socket.fileno() >= 0:
                    active_socket.settimeout(remaining)
                chunk = response.read1(min(65_536, limit + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
                if len(body) > limit:
                    result["error"] = "response_too_large"
                    return
            result["bytes"] = len(body)
            if length is not None and len(body) != int(length):
                result["error"] = "incomplete_response"
                return
            if response.status == 200:
                media_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
                if media_type != "application/json":
                    result["error"] = "invalid_content_type"
                    return
                try:
                    result["data"] = _strict_json(bytes(body))
                except (ValueError, UnicodeError, RecursionError):
                    result["error"] = "invalid_json"
                    return
            result["error"] = None
        except ssl.SSLCertVerificationError:
            result["error"] = "tls_verification_failed"
        except (TimeoutError, socket.timeout):
            result["error"] = "timeout"
        except ssl.SSLError:
            result["error"] = "tls_connection_failed"
        except (OSError, http.client.HTTPException, ValueError):
            result["error"] = "connection_failed"
        except Exception:
            result["error"] = "request_failed"
        finally:
            if response is not None:
                response.close()
            if connection is not None:
                try:
                    connection.close()
                except OSError:
                    pass
            done.set()

    # DNS and header parsing can otherwise outlive a per-socket inactivity timer.
    thread = threading.Thread(target=worker, name="site-check-request", daemon=True)
    thread.start()
    if not done.wait(timeout):
        cancelled.set()
        active_socket = state.get("socket")
        if active_socket is not None:
            try:
                active_socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        return {"http_status": None, "headers": {}, "data": None, "error": "timeout",
                "bytes": 0, "elapsed_ms": round((time.monotonic() - started) * 1000, 3)}
    result["elapsed_ms"] = round((time.monotonic() - started) * 1000, 3)
    return result


def _missing_headers(headers: dict) -> list[str]:
    failures = []
    checks = {
        "cache-control": "no-store" in [part.strip().lower() for part in headers.get("cache-control", "").split(",")],
        "x-content-type-options": headers.get("x-content-type-options", "").lower() == "nosniff",
        "referrer-policy": headers.get("referrer-policy", "").lower() == "no-referrer",
        "x-frame-options": headers.get("x-frame-options", "").lower() == "deny",
    }
    csp = {part.strip().lower() for part in headers.get("content-security-policy", "").split(";") if part.strip()}
    checks["content-security-policy"] = {
        "default-src 'self'", "object-src 'none'", "base-uri 'none'", "frame-ancestors 'none'"
    } <= csp
    for name, passed in checks.items():
        if not passed:
            failures.append(name)
    return failures


def _safe_version(value, token: str) -> bool:
    return isinstance(value, str) and _VERSION.fullmatch(value) is not None and token not in value


def _count(value) -> bool:
    return type(value) is int and 0 <= value <= 2**63 - 1


def _checkpoint(value, token: str) -> dict | None:
    if (not isinstance(value, dict) or not _count(value.get("count"))
            or not isinstance(value.get("head"), str) or not _HEAD.fullmatch(value["head"])
            or token in value["head"]):
        return None
    return {"count": value["count"], "head": value["head"]}


def check_site(base_url: str, token: str, pilot_id: str | None = None, *,
               timeout: float = REQUEST_TIMEOUT, max_response_bytes: int = RESPONSE_LIMIT) -> dict:
    origin = validate_base_url(base_url)
    if not isinstance(token, str) or not _TOKEN.fullmatch(token):
        raise PreflightError("invalid_token_file")
    if token in origin.url or (pilot_id is not None and (
            not isinstance(pilot_id, str) or not _IDENTIFIER.fullmatch(pilot_id) or token in pilot_id)):
        raise PreflightError("invalid_arguments")
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout) or not 0 < timeout <= 30
            or type(max_response_bytes) is not int or not 1 <= max_response_bytes <= RESPONSE_LIMIT):
        raise PreflightError("invalid_limits")
    report = {
        "schema_version": 1, "tool": "recognition-ops-site-check",
        "checked_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "base_url": origin.url, "ok": False, "checks": [],
        "transport": {"scheme": origin.scheme,
                      "certificate_verification": "required" if origin.scheme == "https" else "loopback_http",
                      "redirects": "rejected", "request_timeout_seconds": timeout,
                      "max_response_bytes": max_response_bytes},
        "service_version": None, "contract_version": None, "catalog_count": None,
        "checkpoint": None,
        "scope": {"read_only": True, "field_performance_established": False,
                  "site_approval_granted": False, "source_truth_verified": False},
    }

    def probe(name, route, authenticated, expected_status, validate):
        response = _fetch(origin, route, token if authenticated else None,
                          timeout=timeout, limit=max_response_bytes)
        missing = _missing_headers(response["headers"]) if response["http_status"] is not None else []
        error = response["error"]
        if error is None and response["http_status"] != expected_status:
            error = "unexpected_http_status"
        if error is None:
            try:
                valid = validate(response["data"])
            except (TypeError, ValueError, KeyError, AttributeError):
                valid = False
            if not valid:
                error = "invalid_response_schema"
        if error is None and missing:
            error = "security_headers_missing"
        report["checks"].append({"name": name, "status": "pass" if error is None else "fail",
                                 "code": error or "ok", "http_status": response["http_status"],
                                 "elapsed_ms": response["elapsed_ms"], "response_bytes": response["bytes"],
                                 "missing_security_headers": missing})
        return response["data"] if error is None else None

    probe("public_health", "/healthz", False, 200,
          lambda data: isinstance(data, dict) and data.get("status") == "ok")
    probe("public_readiness", "/readyz", False, 200,
          lambda data: isinstance(data, dict) and data.get("status") == "ready")
    probe("catalog_requires_authentication", "/api/catalog", False, 401, lambda _: True)
    authorized_routes = ["authenticated_session", "authenticated_catalog", "audit_integrity"]
    if pilot_id is not None:
        authorized_routes.append("pilot_counts")
    if not all(check["status"] == "pass" for check in report["checks"]):
        # A wrong origin or a broken public perimeter receives no bearer token.
        report["checks"].extend({"name": name, "status": "skipped", "code": "public_preflight_failed"}
                                for name in authorized_routes)
        return report

    session = probe("authenticated_session", "/api/session", True, 200,
                    lambda data: isinstance(data, dict) and isinstance(data.get("role"), str)
                    and data["role"] in {"admin", "operator", "reader"}
                    and _safe_version(data.get("version"), token))
    if session is not None:
        report["service_version"] = session["version"]

    def valid_catalog(data):
        if (not isinstance(data, dict) or not isinstance(data.get("applications"), list)
                or len(data["applications"]) != 30 or not _safe_version(data.get("contract_version"), token)):
            return False
        identifiers = [item.get("id") if isinstance(item, dict) else None for item in data["applications"]]
        return (all(isinstance(item, str) and _IDENTIFIER.fullmatch(item) for item in identifiers)
                and len(set(identifiers)) == 30)

    catalog = probe("authenticated_catalog", "/api/catalog", True, 200, valid_catalog)
    if catalog is not None:
        report["catalog_count"] = 30
        report["contract_version"] = catalog["contract_version"]
    audit = probe("audit_integrity", "/api/audit", True, 200,
                  lambda data: isinstance(data, dict) and data.get("ok") is True
                  and data.get("errors") == [] and _checkpoint(data, token) is not None)
    if audit is not None:
        report["checkpoint"] = _checkpoint(audit, token)
    if pilot_id is not None:
        def valid_pilot(data):
            if (not isinstance(data, dict) or not isinstance(data.get("counts"), dict)
                    or not isinstance(data.get("outcomes"), dict)
                    or not isinstance(data.get("pilot"), dict) or data["pilot"].get("id") != pilot_id
                    or _checkpoint(data.get("checkpoint"), token) is None):
                return False
            counts, outcomes = data["counts"], data["outcomes"]
            if (not all(_count(counts.get(key)) for key in _COUNT_KEYS)
                    or not all(_count(outcomes.get(key)) for key in _OUTCOME_KEYS)):
                return False
            return (all(counts[key] <= counts["planned"] for key in _COUNT_KEYS)
                    and counts["evaluated"] <= counts["due"] <= counts["planned"]
                    and sum(counts[key] for key in _COUNT_KEYS if key not in {"planned", "due"}) == counts["planned"]
                    and sum(outcomes[key] for key in _OUTCOME_KEYS) == counts["evaluated"])
        pilot = probe("pilot_counts", f"/api/pilots/{pilot_id}/report", True, 200, valid_pilot)
        if pilot is not None:
            report["pilot"] = {"id": pilot_id,
                               "counts": {key: pilot["counts"][key] for key in _COUNT_KEYS},
                               "outcomes": {key: pilot["outcomes"][key] for key in _OUTCOME_KEYS},
                               "checkpoint": _checkpoint(pilot["checkpoint"], token)}
    report["ok"] = all(check["status"] == "pass" for check in report["checks"])
    return report


def _read_token(path: str | Path) -> str:
    descriptor = None
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode) or details.st_mode & 0o077 or details.st_size > 256:
            raise PreflightError("invalid_token_file")
        with os.fdopen(descriptor, "r", encoding="ascii") as stream:
            descriptor = None
            value = stream.read(257).strip()
        if not _TOKEN.fullmatch(value):
            raise PreflightError("invalid_token_file")
        return value
    except (OSError, UnicodeError):
        raise PreflightError("invalid_token_file") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _write_report(path: str | Path, content: str) -> None:
    descriptor = None
    created = False
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        created = True
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            descriptor = None
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        raise PreflightError("output_exists") from None
    except OSError:
        if created:
            try:
                Path(path).unlink(missing_ok=True)
            except OSError:
                pass
        raise PreflightError("output_write_failed") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default can echo unrecognized arguments containing secrets.
        raise PreflightError("invalid_arguments")


def main(argv=None) -> int:
    try:
        if sys.version_info[:2] != (3, 12):
            raise PreflightError("python_3_12_required")
        parser = _Parser(description=__doc__)
        parser.add_argument("--base-url", required=True)
        parser.add_argument("--token-file", required=True)
        parser.add_argument("--pilot-id")
        parser.add_argument("--output")
        args = parser.parse_args(argv)
        validate_base_url(args.base_url)
        if args.output is not None and os.path.lexists(args.output):
            raise PreflightError("output_exists")
        token = _read_token(args.token_file)
        report = check_site(args.base_url, token, args.pilot_id)
        encoded = json.dumps(report, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2) + "\n"
        if args.output is not None:
            _write_report(args.output, encoded)
        print(encoded, end="")
        return 0 if report["ok"] else 1
    except PreflightError as error:
        print(json.dumps({"ok": False, "error": {"code": error.code},
                          "scope": {"field_performance_established": False, "site_approval_granted": False}}))
        return 2
    except Exception:
        print(json.dumps({"ok": False, "error": {"code": "preflight_failed"},
                          "scope": {"field_performance_established": False, "site_approval_granted": False}}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
