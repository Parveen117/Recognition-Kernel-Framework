"""Run the built image as an unprivileged service and check restart persistence."""

import argparse
import json
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid


def docker(*arguments, required=True):
    try:
        result = subprocess.run(["docker", *arguments], text=True, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Container command timed out; inspect the Docker daemon locally.") from None
    if required and result.returncode:
        # The run arguments include generated credentials; do not echo them.
        raise RuntimeError("Container command failed; inspect the Docker daemon locally.")
    return result.stdout.strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="recognition-ops:ci")
    args = parser.parse_args(argv)
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("Python 3.12 is required.")
    if shutil.which("docker") is None:
        print("Docker is unavailable; the container smoke check did not run.", file=sys.stderr)
        return 2
    suffix = uuid.uuid4().hex[:12]
    name = "recognition-smoke-" + suffix
    volume = name + "-data"
    token = secrets.token_urlsafe(32)
    docker("volume", "create", volume)
    try:
        docker("run", "-d", "--name", name, "--read-only", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges:true", "--pids-limit", "128",
               "--tmpfs", "/tmp:size=16m,noexec,nosuid", "-p", "127.0.0.1::8080",
               "--mount", f"type=volume,source={volume},target=/data",
               "-e", "RKF_ADMIN_TOKEN=" + token, "-e", "RKF_ALLOWED_HOSTS=127.0.0.1,localhost", args.image)
        binding = docker("port", name, "8080/tcp").splitlines()[0]
        base = "http://" + binding

        def request(path, payload=None, key=None, authenticate=True):
            headers = {"Content-Type": "application/json"}
            if authenticate:
                headers["Authorization"] = "Bearer " + token
            if key:
                headers["Idempotency-Key"] = key
            data = None if payload is None else json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(base + path, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                return json.load(response)

        def wait_ready():
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                try:
                    if request("/readyz", authenticate=False)["status"] == "ready":
                        return
                except (OSError, ValueError):
                    pass
                time.sleep(0.25)
            state = docker("inspect", "--format", "{{.State.Status}}/{{.State.ExitCode}}", name, required=False)
            raise RuntimeError("Container did not become ready; runtime state: " + state)

        wait_ready()
        if docker("exec", name, "id", "-u") != "10001":
            raise RuntimeError("Container did not run as the documented unprivileged user.")
        try:
            request("/api/catalog", authenticate=False)
            raise RuntimeError("Protected API accepted an unauthenticated request.")
        except urllib.error.HTTPError as error:
            if error.code != 401:
                raise RuntimeError("Unexpected authentication response.") from None
        assert len(request("/api/catalog")["applications"]) == 30
        request("/api/profiles", {"id": "smoke-policy", "app_id": "ai.sum_reconciliation", "name": "Smoke policy", "policy": {"unit": "count"}})
        request("/api/sources", {"id": "smoke-source", "kind": "report", "reference": "generated-smoke-input", "subject": "smoke-subject"})
        result = request("/api/records", {"app_id": "ai.sum_reconciliation", "profile_id": "smoke-policy", "subject": "smoke-subject",
                         "occurred_at": "2020-01-01T12:00:00Z", "sources": ["smoke-source"],
                         "inputs": {"reported_total": "0.3", "terms": ["0.1", "0.2"], "unit": "count", "calculation_id": "smoke-calc"}}, key="smoke-request")
        record_id = result["record"]["id"]
        assert result["record"]["result"]["status"] == "accepted"
        before = request("/api/audit")
        docker("restart", name)
        # An automatically allocated host port can change when Docker reconnects
        # the container network. Discover the current endpoint before probing it.
        binding = docker("port", name, "8080/tcp").splitlines()[0]
        base = "http://" + binding
        wait_ready()
        assert request("/api/records/" + record_id)["id"] == record_id
        after = request("/api/audit")
        assert before["ok"] and after["ok"]
        assert (before["count"], before["head"]) == (after["count"], after["head"])
        print("PASS: unprivileged container, authentication, 30 contracts, exact decimal ingestion and restart persistence.")
        return 0
    finally:
        docker("rm", "-f", name, required=False)
        docker("volume", "rm", volume, required=False)


if __name__ == "__main__":
    raise SystemExit(main())
