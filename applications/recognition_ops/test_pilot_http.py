"""Pilot enrollment, strict CSV ingestion and full-denominator HTTP controls."""

from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from .api import create_app
from .config import Settings
from .grid_csv import REQUIRED_COLUMNS
from .__main__ import main
from .store import Store


class PilotHTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = "2026-12-15T00:00:00Z"
        self.path = Path(self.tmp.name) / "evidence.sqlite3"
        self.tokens = {role: secrets.token_urlsafe(32) for role in ("admin", "operator", "reader")}
        self.store = Store(self.path, clock=lambda: self.now)
        self.client = self.enterContext(TestClient(create_app(
            Settings(self.path, self.tokens, ("testserver",)), store=self.store)))
        self.profile = {"id": "grid-policy", "app_id": "grid.warning_outcome", "name": "Pilot policy",
                        "policy": {"minimum_lead_seconds": 3600, "max_observation_age_seconds": 172800}}
        self.assertEqual(self.client.post("/api/profiles", json=self.profile, headers=self.headers()).status_code, 201)
        for source, kind in (("forecast-feed", "forecast"), ("observation-feed", "observation"), ("retained-extra", "report")):
            self.assertEqual(self.client.post("/api/sources", json={"id": source, "kind": kind,
                "reference": "synthetic-" + source}, headers=self.headers()).status_code, 201)
        self.plan = {
            "id": "grid-pilot", "name": "Synthetic complete-cohort control", "profile_id": "grid-policy",
            "subjects": ["asset-1", "asset-2"], "window_start": "2026-12-16T00:00:00Z",
            "window_end": "2026-12-16T02:00:00Z", "window_seconds": 3600,
            "data_mode": "synthetic", "event_definition": "A supplied synthetic outage label for the entire window.",
            "forecast_source_id": "forecast-feed", "observation_source_id": "observation-feed",
        }
        response = self.client.post("/api/pilots", json=self.plan, headers=self.headers())
        self.assertEqual(response.status_code, 201, response.text)

    def headers(self, role="admin", **extra):
        return {"Authorization": "Bearer " + self.tokens[role], **extra}

    def row(self, **changes):
        value = {"request_id": "row-1", "subject": "asset-1", "occurred_at": "2026-12-16T02:00:00Z",
                 "forecast_window_start": "2026-12-16T00:00:00Z", "forecast_window_end": "2026-12-16T01:00:00Z",
                 "warning_issued_at": "2026-12-15T22:00:00Z", "prediction": "true", "observation": "true",
                 "observed_at": "2026-12-16T01:05:00Z", "observation_complete": "true"}
        value.update(changes)
        return value

    def csv(self, *rows, columns=None):
        columns = columns or list(REQUIRED_COLUMNS) + ["supersedes", "sources_json"]
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
        return stream.getvalue()

    def upload(self, *rows, role="operator", raw=None):
        return self.client.post("/api/pilots/grid-pilot/import/csv", content=raw if raw is not None else self.csv(*rows),
            headers=self.headers(role, **{"Content-Type": "text/csv"}))

    def report(self):
        response = self.client.get("/api/pilots/grid-pilot/report", headers=self.headers("reader"))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_pilot_endpoints_require_authentication_and_admin_enrollment(self):
        for route in ("/api/pilots", "/api/pilots/grid-pilot", "/api/pilots/grid-pilot/report"):
            self.assertEqual(self.client.get(route).status_code, 401)
        plan = dict(self.plan, id="second-pilot")
        for role in ("operator", "reader"):
            self.assertEqual(self.client.post("/api/pilots", json=plan, headers=self.headers(role)).status_code, 403)
        self.assertEqual(self.upload(self.row(), role="reader").status_code, 403)
        self.assertEqual(self.client.get("/api/pilots", headers=self.headers("reader")).json()["items"][0]["id"], "grid-pilot")
        self.assertEqual(self.client.post("/api/pilots", json=self.plan, headers=self.headers()).status_code, 409)

    def test_plan_fields_are_strict_and_no_caller_supplied_audit_identity(self):
        for changes in ({"window_seconds": True}, {"subjects": ["asset-1", "asset-1"]},
                        {"actor": "admin"}, {"plan_digest": "0" * 64}, {"data_mode": "validated"}):
            with self.subTest(changes=changes):
                plan = dict(self.plan, id="invalid-plan", **changes)
                self.assertEqual(self.client.post("/api/pilots", json=plan, headers=self.headers()).status_code, 422)

    def test_selected_incident_upload_cannot_shrink_the_planned_denominator(self):
        self.now = "2026-12-16T02:00:00Z"
        response = self.upload(self.row(), self.row(request_id="quiet-1", subject="asset-2", prediction="false", observation="false"))
        self.assertEqual(response.status_code, 200, response.text)
        report = self.report()
        self.assertEqual((report["counts"]["planned"], report["counts"]["due"], report["counts"]["evaluated"], report["counts"]["missing"]), (4, 4, 2, 2))
        self.assertEqual(report["outcomes"], {"hit": 1, "missed_warning": 0, "false_warning": 0, "correct_quiet": 1})
        self.assertEqual((report["ratios"]["coverage"]["numerator"], report["ratios"]["coverage"]["denominator"]), (2, 4))
        self.assertFalse(report["gates"]["complete_due_coverage"])
        self.assertFalse(report["gates"]["field_validation_established"])
        self.assertEqual(report["evaluation_modes"]["retrospective"], 2)

    def test_blank_observation_and_missing_rows_are_never_quiet(self):
        self.now = "2026-12-16T02:00:00Z"
        response = self.upload(self.row(prediction="false", observation="", observed_at="", observation_complete="false"))
        self.assertEqual(response.status_code, 200, response.text)
        record_id = response.json()["items"][0]["record"]["id"]
        self.client.post(f"/api/records/{record_id}/review", json={"decision": "resolved", "note": "Fixture review only"}, headers=self.headers("operator"))
        report = self.report()
        self.assertEqual((report["counts"]["pending"], report["counts"]["missing"], report["counts"]["evaluated"]), (1, 3, 0))
        self.assertEqual(report["outcomes"]["correct_quiet"], 0)
        self.assertIsNone(report["ratios"]["precision"]["value"])
        self.assertIsNone(report["ratios"]["recall"]["value"])

    def test_pending_completion_retains_prediction_and_extra_sources(self):
        self.now = "2026-12-15T23:00:00Z"
        first = self.upload(self.row(occurred_at=self.now, observation="", observed_at="", observation_complete="false",
                                     sources_json='["retained-extra"]'))
        self.assertEqual(first.status_code, 200, first.text)
        original = first.json()["items"][0]["record"]
        self.now = "2026-12-16T02:00:00Z"
        completion = self.row(request_id="completion", supersedes=original["id"])
        self.assertEqual(self.upload(completion).status_code, 422)
        completion["sources_json"] = '["retained-extra"]'
        response = self.upload(completion)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["items"][0]["replayed"])
        repeated = self.upload(completion)
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertTrue(repeated.json()["items"][0]["replayed"])
        report = self.report()
        self.assertEqual(report["counts"]["evaluated"], 1)
        self.assertEqual(report["evaluation_modes"]["prospectively_registered"], 1)
        retained = self.client.get('/api/records/' + original["id"], headers=self.headers()).json()
        self.assertIsNone(retained["inputs"]["observation"])
        self.assertEqual(retained["inputs"]["prediction"], True)

    def test_outside_cohort_row_rolls_back_the_entire_csv_batch(self):
        self.now = "2026-12-16T02:00:00Z"
        before = self.client.get("/api/audit", headers=self.headers()).json()
        response = self.upload(self.row(), self.row(request_id="outside", subject="asset-outside"))
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get("/api/records", headers=self.headers()).json()["total"], 0)
        after = self.client.get("/api/audit", headers=self.headers()).json()
        self.assertEqual((before["count"], before["head"]), (after["count"], after["head"]))

    def test_csv_accepts_equivalent_offset_window_but_not_unplanned_intervals(self):
        self.now = "2026-12-16T02:00:00Z"
        equivalent = self.row(forecast_window_start="2026-12-16T05:30:00+05:30", forecast_window_end="2026-12-16T06:30:00+05:30")
        response = self.upload(equivalent)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.report()["counts"]["evaluated"], 1)
        response = self.upload(self.row(request_id="shifted", subject="asset-2", forecast_window_start="2026-12-16T00:30:00Z",
                                         forecast_window_end="2026-12-16T01:30:00Z", observed_at="2026-12-16T01:35:00Z"))
        self.assertEqual(response.status_code, 422, response.text)

    def test_csv_rejects_blank_predictions_duplicate_columns_and_oversized_batches(self):
        self.now = "2026-12-16T02:00:00Z"
        malformed = [self.csv(self.row(prediction="")), self.csv(self.row(prediction="0")),
                     self.csv(self.row(observation_complete="TRUE")), self.csv(),
                     self.csv(self.row(), columns=list(REQUIRED_COLUMNS) + ["request_id"]),
                     self.csv(self.row(sources_json='["retained-extra","retained-extra"]')),
                     self.csv(*(self.row(request_id="row-" + str(i)) for i in range(101)))]
        for value in malformed:
            with self.subTest(size=len(value)):
                self.assertEqual(self.upload(raw=value).status_code, 422)
        self.assertEqual(self.client.get("/api/records", headers=self.headers()).json()["total"], 0)

    def test_pilot_import_retains_content_type_body_limits_and_private_errors(self):
        self.assertEqual(self.client.post("/api/pilots/grid-pilot/import/csv", json={}, headers=self.headers()).status_code, 415)
        self.assertEqual(self.upload(raw="x" * 1_048_577).status_code, 413)
        secret_fixture = "private-row-not-for-error-output"
        response = self.upload(self.row(prediction=secret_fixture))
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(secret_fixture, response.text)
        self.assertNotIn(self.tokens["operator"], response.text)

    def test_report_excludes_wrong_profile_and_missing_observation_reference(self):
        self.now = "2026-12-16T02:00:00Z"
        other = dict(self.profile, id="other-policy")
        self.assertEqual(self.client.post("/api/profiles", json=other, headers=self.headers()).status_code, 201)
        from .grid_csv import parse_grid_csv
        payload = parse_grid_csv(self.csv(self.row()).encode(), self.plan)[0]["payload"]
        payload["profile_id"] = "other-policy"
        response = self.client.post("/api/records", json=payload, headers=self.headers("operator", **{"Idempotency-Key": "wrong-policy"}))
        self.assertEqual(response.status_code, 201, response.text)
        payload = parse_grid_csv(self.csv(self.row(subject="asset-2")).encode(), self.plan)[0]["payload"]
        payload["sources"] = ["forecast-feed"]
        response = self.client.post("/api/records", json=payload, headers=self.headers("operator", **{"Idempotency-Key": "wrong-source"}))
        self.assertEqual(response.status_code, 201, response.text)
        report = self.report()
        self.assertEqual(report["counts"]["policy_mismatch"], 1)
        self.assertEqual(report["counts"]["source_mismatch"], 1)
        self.assertEqual(report["counts"]["evaluated"], 0)
        self.assertFalse(report["gates"]["no_cell_mismatches"])

    def test_report_checkpoint_restart_and_cli_export_are_consistent(self):
        self.now = "2026-12-16T02:00:00Z"
        self.assertEqual(self.upload(self.row()).status_code, 200)
        report = self.report()
        audit = self.client.get("/api/audit", headers=self.headers()).json()
        self.assertEqual(report["checkpoint"], {"count": audit["count"], "head": audit["head"]})
        with TestClient(create_app(Settings(self.path, self.tokens, ("testserver",)))) as restarted:
            response = restarted.get("/api/pilots/grid-pilot/report", headers=self.headers("reader"))
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["plan_digest"], report["plan_digest"])
            self.assertEqual(response.json()["counts"]["planned"], 4)
            self.assertIn("attachment", response.headers["Content-Disposition"])
            for token in self.tokens.values():
                self.assertNotIn(token, response.text)
        output = Path(self.tmp.name) / "pilot.json"
        with patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(main(["pilot-report", "--db", str(self.path), "--pilot-id", "grid-pilot", "--output", str(output)]), 0)
        self.assertEqual(json.loads(output.read_text())["plan_digest"], report["plan_digest"])
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        with patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(main(["pilot-report", "--db", str(self.path), "--pilot-id", "grid-pilot", "--output", str(output)]), 2)


if __name__ == "__main__":
    unittest.main()
