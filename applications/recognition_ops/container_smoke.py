"""Run the built image as an unprivileged service and check restart persistence."""

import argparse
import csv
from datetime import datetime, timedelta, timezone
import io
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

        def request(path, payload=None, key=None, authenticate=True, csv_text=None, text_response=False):
            headers = {"Content-Type": "text/csv" if csv_text is not None else "application/json"}
            if authenticate:
                headers["Authorization"] = "Bearer " + token
            if key:
                headers["Idempotency-Key"] = key
            data = None if payload is None else json.dumps(payload).encode("utf-8")
            if csv_text is not None:
                data = csv_text.encode("utf-8")
            req = urllib.request.Request(base + path, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.read().decode("utf-8") if text_response else json.load(response)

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
        # Exercise the new flat workflow through the actual packaged HTTP server.
        application = "/api/applications/ai.sum_reconciliation"
        schema = request(application + "/csv-schema")
        template = request(application + "/template.csv", text_response=True)
        flat_columns = [column["name"] for column in schema["columns"]]
        assert list(csv.reader(io.StringIO(template))) == [flat_columns]
        assert "RecognitionApplicationData" in request("/static/application-data.js", authenticate=False, text_response=True)
        flat_stream = io.StringIO(newline="")
        flat_writer = csv.DictWriter(flat_stream, fieldnames=flat_columns)
        flat_writer.writeheader()
        flat_writer.writerow({"request_id": "flat-smoke-request", "profile_id": "smoke-policy",
            "subject": "smoke-subject", "occurred_at": "2020-01-01T12:00:00Z",
            "sources_json": '["smoke-source"]', "reported_total": "0.3",
            "terms": "[0.1,0.2]", "unit": "count", "calculation_id": "flat-smoke-calc"})
        flat_input = flat_stream.getvalue()
        preview_checkpoint = request("/api/audit")
        preview = request(application + "/preview/csv", csv_text=flat_input)
        assert preview["preview"] and preview["summary"]["accepted"] == 1
        assert preview["rows"][0]["result"]["metrics"]["computed_total"] == "0.3"
        unchanged = request("/api/audit")
        assert (preview_checkpoint["count"], preview_checkpoint["head"]) == (unchanged["count"], unchanged["head"])
        flat_record = request(application + "/import/csv", csv_text=flat_input)["items"][0]["record"]
        assert request(application + "/import/csv", csv_text=flat_input)["items"][0]["replayed"]
        application_report = request(application + "/report")
        assert application_report["scope"] == "uploaded_records" and application_report["population_coverage"] == "unknown"
        assert application_report["counts"]["current"] == application_report["counts"]["accepted"] == 2
        # A deliberately partial synthetic cohort exercises the real deployment
        # path without claiming field performance or filling missing windows.
        stamp = lambda value: value.isoformat(timespec="seconds").replace("+00:00", "Z")
        now = datetime.now(timezone.utc).replace(microsecond=0)
        end = now.replace(minute=0, second=0)
        start = end - timedelta(hours=2)
        issued = start - timedelta(hours=1)
        request("/api/profiles", {"id": "grid-smoke-policy", "app_id": "grid.warning_outcome",
            "name": "Synthetic container control", "policy": {"minimum_lead_seconds": 60, "max_observation_age_seconds": 3600}})
        for source, kind in (("grid-smoke-forecast", "forecast"), ("grid-smoke-observation", "observation")):
            request("/api/sources", {"id": source, "kind": kind, "reference": "generated-container-control"})
        request("/api/pilots", {"id": "grid-smoke-pilot", "name": "Synthetic partial cohort",
            "profile_id": "grid-smoke-policy", "subjects": ["grid-smoke-a", "grid-smoke-b"],
            "window_start": stamp(start), "window_end": stamp(end), "window_seconds": 3600,
            "data_mode": "synthetic", "event_definition": "A generated outage label for the complete window.",
            "forecast_source_id": "grid-smoke-forecast", "observation_source_id": "grid-smoke-observation"})
        from .grid_csv import REQUIRED_COLUMNS
        columns = list(REQUIRED_COLUMNS) + ["supersedes"]
        grid_row = {"request_id": "grid-smoke-pending", "subject": "grid-smoke-a",
            "occurred_at": stamp(issued), "forecast_window_start": stamp(start),
            "forecast_window_end": stamp(start + timedelta(hours=1)), "warning_issued_at": stamp(issued),
            "prediction": "true", "observation": "", "observed_at": "", "observation_complete": "false"}

        def grid_csv(row):
            stream = io.StringIO(newline="")
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerow(row)
            return stream.getvalue()

        pending = request("/api/pilots/grid-smoke-pilot/import/csv", csv_text=grid_csv(grid_row))["items"][0]["record"]
        report = request("/api/pilots/grid-smoke-pilot/report")
        assert (report["counts"]["planned"], report["counts"]["pending"], report["counts"]["missing"]) == (4, 1, 3)
        grid_row.update(request_id="grid-smoke-complete", occurred_at=stamp(now), observation="true",
                        observed_at=stamp(now), observation_complete="true", supersedes=pending["id"])
        request("/api/pilots/grid-smoke-pilot/import/csv", csv_text=grid_csv(grid_row))
        report = request("/api/pilots/grid-smoke-pilot/report")
        assert report["counts"]["evaluated"] == 1 and report["counts"]["missing"] == 3
        assert report["outcomes"]["hit"] == 1 and not report["gates"]["complete_due_coverage"]
        before = request("/api/audit")
        docker("restart", name)
        # An automatically allocated host port can change when Docker reconnects
        # the container network. Discover the current endpoint before probing it.
        binding = docker("port", name, "8080/tcp").splitlines()[0]
        base = "http://" + binding
        wait_ready()
        assert request("/api/records/" + record_id)["id"] == record_id
        assert request("/api/records/" + flat_record["id"])["result"] == flat_record["result"]
        assert request(application + "/report")["counts"] == application_report["counts"]
        after = request("/api/audit")
        assert before["ok"] and after["ok"]
        assert (before["count"], before["head"]) == (after["count"], after["head"])
        restored = request("/api/pilots/grid-smoke-pilot/report")
        assert restored["plan_digest"] == report["plan_digest"] and restored["counts"] == report["counts"]
        assert restored["checkpoint"] == {"count": after["count"], "head": after["head"]}
        from .site_check import check_site
        preflight = check_site(base, token, "grid-smoke-pilot")
        assert preflight["ok"] and len(preflight["checks"]) == 7
        assert preflight["checkpoint"] == restored["checkpoint"]
        assert preflight["pilot"]["counts"] == restored["counts"]
        print("PASS: unprivileged container, authentication, 30 contracts, exact decimals, flat CSV preview/import/report, complete-cohort grid import, restart persistence and read-only site preflight.")
        return 0
    finally:
        docker("rm", "-f", name, required=False)
        docker("volume", "rm", volume, required=False)


if __name__ == "__main__":
    raise SystemExit(main())
