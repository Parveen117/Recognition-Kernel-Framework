"""Read-only site preflight regressions against disposable loopback servers."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import ssl
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from . import site_check


TOKEN = "synthetic_preflight_credential_" + "x" * 20
HEAD = "b" * 64
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; "
                               "connect-src 'self'; object-src 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'; form-action 'self'",
}
PILOT = {
    "pilot": {"id": "pilot-1", "private_source_note": "private-payload-must-not-be-returned"},
    "checkpoint": {"count": 7, "head": HEAD},
    "counts": {"planned": 2, "due": 1, "evaluated": 1, "missing": 0, "pending": 0,
               "scheduled": 1, "policy_mismatch": 0, "source_mismatch": 0, "conflict": 0},
    "outcomes": {"hit": 1, "missed_warning": 0, "false_warning": 0, "correct_quiet": 0},
    "cells": [{"raw_record": "private-payload-must-not-be-returned"}],
}


@contextmanager
def mock_site(overrides=None):
    requests = []
    responses = {
        ("/healthz", False): (200, {"status": "ok"}, {}),
        ("/readyz", False): (200, {"status": "ready"}, {}),
        ("/api/catalog", False): (401, {"detail": "Authentication required."}, {}),
        ("/api/session", True): (200, {"role": "reader", "version": "0.2.0"}, {}),
        ("/api/catalog", True): (200, {"applications": [{"id": f"application-{n}"} for n in range(30)],
                                            "contract_version": "recognition-ops-1"}, {}),
        ("/api/audit", True): (200, {"ok": True, "count": 7, "head": HEAD,
                                         "errors": [], "external_checkpoint_checked": False}, {}),
        ("/api/pilots/pilot-1/report", True): (200, PILOT, {}),
    }
    responses.update(overrides or {})

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            authenticated = self.headers.get("Authorization") == "Bearer " + TOKEN
            requests.append({"method": "GET", "path": self.path,
                             "authorization_present": self.headers.get("Authorization") is not None})
            response = responses.get((self.path, authenticated), (404, {}, {}))
            if callable(response):
                response(self)
                return
            status, payload, extra = response
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(status)
            headers = {**SECURITY_HEADERS, "Content-Type": "application/json", **extra}
            for name, value in headers.items():
                if value is not None:
                    self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.01), daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class SiteCheckTests(unittest.TestCase):
    def test_successful_check_is_read_only_and_contains_no_payload_or_token(self):
        with mock_site() as (url, requests):
            result = site_check.check_site(url, TOKEN, "pilot-1")
        self.assertTrue(result["ok"])
        self.assertEqual(result["service_version"], "0.2.0")
        self.assertEqual(result["catalog_count"], 30)
        self.assertEqual(result["checkpoint"], {"count": 7, "head": HEAD})
        self.assertEqual(result["pilot"]["counts"], PILOT["counts"])
        self.assertEqual(len(requests), 7)
        self.assertTrue(all(request["method"] == "GET" for request in requests))
        self.assertTrue(all(not request["authorization_present"] for request in requests[:3]))
        encoded = json.dumps(result)
        self.assertNotIn(TOKEN, encoded)
        self.assertNotIn("private-payload-must-not-be-returned", encoded)
        self.assertFalse(result["scope"]["field_performance_established"])
        self.assertFalse(result["scope"]["site_approval_granted"])

    def test_url_validation_rejects_ambiguous_origins_and_non_loopback_http(self):
        for url in ("http://ops.example.org", "http://127.1", "http://127.0.0.2", "http://2130706433",
                    "http://localhost.example.org", "ftp://ops.example.org", "https://user:secret@ops.example.org",
                    "https://ops.example.org?", "https://ops.example.org?key=value", "https://ops.example.org#",
                    "https://ops.example.org/api", "https://ops.example.org//", "https://ops.example.org/%2f",
                    "https://ops.example.org:0", "https://ops.example.org:65536", "https://ops.example.org:",
                    " https://ops.example.org", "https://ops.example.org\n", "https://ops.example.org\\x"):
            with self.subTest(url=url), self.assertRaises(site_check.PreflightError):
                site_check.validate_base_url(url)
        for url in ("https://ops.example.org", "http://127.0.0.1:8080", "http://localhost:8080", "http://[::1]:8080"):
            with self.subTest(url=url):
                self.assertEqual(site_check.validate_base_url(url + "/").url, url)

    def test_cross_origin_redirect_is_not_followed_with_or_without_bearer(self):
        with mock_site() as (destination, received):
            redirect = (302, {}, {"Location": destination + "/capture"})
            with mock_site({("/api/session", True): redirect}) as (origin, requests):
                result = site_check.check_site(origin, TOKEN)
            self.assertFalse(result["ok"])
            check = next(item for item in result["checks"] if item["name"] == "authenticated_session")
            self.assertEqual(check["code"], "redirect_rejected")
            self.assertEqual(received, [])
            self.assertTrue(any(item["path"] == "/api/session" and item["authorization_present"] for item in requests))
            with mock_site({("/api/catalog", False): redirect}) as (origin, requests):
                failed = site_check.check_site(origin, TOKEN)
            self.assertFalse(failed["ok"])
            self.assertEqual(received, [])
            self.assertTrue(all(not item["authorization_present"] for item in requests))

    def test_same_origin_redirect_is_also_not_followed(self):
        with mock_site({("/api/session", True): (307, {}, {"Location": "/capture"})}) as (url, requests):
            result = site_check.check_site(url, TOKEN)
        self.assertFalse(result["ok"])
        self.assertFalse(any(item["path"] == "/capture" for item in requests))

    def test_https_uses_verified_tls_context_without_session_key_logging(self):
        with patch.dict(os.environ, {"SSLKEYLOGFILE": "/not/a/real/output/path"}):
            context = site_check._tls_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertIsNone(context.keylog_filename)
        with patch.object(site_check.http.client, "HTTPSConnection") as https:
            https.return_value.connect.side_effect = ssl.SSLCertVerificationError("untrusted certificate")
            result = site_check._fetch(site_check.validate_base_url("https://ops.example.org"),
                                       "/healthz", None, timeout=1, limit=1024)
        self.assertEqual(result["error"], "tls_verification_failed")
        self.assertEqual(https.call_args.kwargs["context"].verify_mode, ssl.CERT_REQUIRED)
        https.return_value.request.assert_not_called()

    def test_security_headers_are_required_and_public_failure_sends_no_token(self):
        with mock_site({("/healthz", False): (200, {"status": "ok"}, {"Cache-Control": None})}) as (url, requests):
            result = site_check.check_site(url, TOKEN)
        self.assertFalse(result["ok"])
        self.assertEqual(result["checks"][0]["code"], "security_headers_missing")
        self.assertIn("cache-control", result["checks"][0]["missing_security_headers"])
        self.assertTrue(all(not request["authorization_present"] for request in requests))

    def test_oversized_and_invalid_json_responses_fail_without_echoing_bytes(self):
        cases = (
            (b'{"status":"ok","private":"' + TOKEN.encode() + b'"}' + b" " * 1024, "response_too_large", 512),
            (b'{"status":"ok","status":"not-ok"}', "invalid_json", 4096),
            (b'{"status":"ok","other":NaN}', "invalid_json", 4096),
        )
        for payload, expected, limit in cases:
            with self.subTest(expected=expected), mock_site({("/healthz", False): (200, payload, {})}) as (url, _):
                result = site_check.check_site(url, TOKEN, max_response_bytes=limit)
            self.assertFalse(result["ok"])
            self.assertEqual(result["checks"][0]["code"], expected)
            self.assertNotIn(TOKEN, json.dumps(result))

    def test_total_deadline_bounds_slow_response_headers(self):
        def slow_headers(handler):
            try:
                for byte in b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{}":
                    handler.connection.sendall(bytes([byte]))
                    time.sleep(0.025)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
        with mock_site({("/healthz", False): slow_headers}) as (url, _):
            started = time.monotonic()
            result = site_check.check_site(url, TOKEN, timeout=0.1)
            elapsed = time.monotonic() - started
        self.assertLess(elapsed, 0.8)
        self.assertFalse(result["ok"])
        self.assertEqual(result["checks"][0]["code"], "timeout")

    def test_catalog_size_and_audit_failures_are_reported_as_failures(self):
        overrides = {
            ("/api/catalog", True): (200, {"applications": [{"id": "only-one"}], "contract_version": "recognition-ops-1"}, {}),
            ("/api/audit", True): (503, {"ok": False, "errors": ["projection_mismatch"]}, {}),
            ("/api/session", True): (200, {"role": [], "version": "0.2.0"}, {}),
        }
        with mock_site(overrides) as (url, _):
            result = site_check.check_site(url, TOKEN)
        self.assertFalse(result["ok"])
        self.assertIsNone(result["checkpoint"])
        self.assertEqual(sum(item["status"] == "fail" for item in result["checks"]), 3)

    def test_pilot_identity_and_count_partition_must_match(self):
        changes = (
            ("pilot", {"id": "different-pilot"}),
            ("counts", {**PILOT["counts"], "missing": 1}),
            ("counts", {**PILOT["counts"], "due": 0}),
        )
        for key, value in changes:
            data = {**deepcopy(PILOT), key: value}
            with self.subTest(key=key), mock_site({("/api/pilots/pilot-1/report", True): (200, data, {})}) as (url, _):
                result = site_check.check_site(url, TOKEN, "pilot-1")
            self.assertFalse(result["ok"])
            self.assertNotIn("pilot", result)
            self.assertEqual(result["checks"][-1]["code"], "invalid_response_schema")

    def test_cli_output_is_private_exclusive_and_contains_no_private_paths(self):
        with tempfile.TemporaryDirectory() as directory, mock_site() as (url, _):
            token_path = Path(directory) / "reader_token"
            fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as stream:
                stream.write(TOKEN + "\n")
            output = Path(directory) / "site-check.json"
            args = ["--base-url", url, "--token-file", str(token_path), "--output", str(output)]
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status = site_check.main(args)
            self.assertEqual(status, 0)
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(output.read_text(), stdout.getvalue())
            self.assertNotIn(str(token_path), stdout.getvalue())
            self.assertNotIn(TOKEN, stdout.getvalue())
            before = output.read_bytes()
            with redirect_stdout(io.StringIO()) as repeated:
                self.assertEqual(site_check.main(args), 2)
            self.assertEqual(json.loads(repeated.getvalue())["error"]["code"], "output_exists")
            self.assertEqual(output.read_bytes(), before)

    def test_invalid_arguments_and_secret_files_never_echo_inputs(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = site_check.main(["--unexpected-secret", TOKEN])
        self.assertEqual(status, 2)
        self.assertNotIn(TOKEN, stdout.getvalue() + stderr.getvalue())
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / "unsafe-secret-file"
            secret.write_text(TOKEN)
            secret.chmod(0o644)
            with self.assertRaises(site_check.PreflightError):
                site_check._read_token(secret)
            secret.chmod(0o600)
            link = Path(directory) / "token-link"
            link.symlink_to(secret)
            with self.assertRaises(site_check.PreflightError):
                site_check._read_token(link)


if __name__ == "__main__":
    unittest.main()
