"""Authenticated prospective workflow checks with synthetic evidence and clock."""

from datetime import datetime
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from .api import create_app
from .config import Settings
from .store import Store
from .test_contracts import sample_case


APP = "water.groundwater_forecast_error"


class ProspectiveHttpTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "evidence.sqlite3"
        self.now = "2026-12-17T09:00:00Z"
        self.store = Store(self.path, clock=lambda: self.now)
        _, profile, _ = sample_case(APP)
        self.store.add_profile(profile, "admin")
        for identifier, kind in (("forecast-fixture", "forecast"), ("observation-fixture", "observation")):
            self.store.add_source({"id": identifier, "kind": kind,
                "reference": "synthetic:" + identifier, "subject": "asset-1"}, "admin")
        self.tokens = {role: secrets.token_urlsafe(32) for role in ("admin", "operator", "reader")}
        self.client = self.enterContext(TestClient(create_app(
            Settings(self.path, self.tokens, ("testserver",)), store=self.store)))
        self.payload = {"profile_id": "profile-1", "subject": "asset-1", "model_id": "groundwater-1",
            "data_mode": "synthetic", "baseline": "100", "learning_rate": "0.2", "min_history": 0,
            "target_at": "2026-12-17T10:00:00Z", "forecast_source_id": "forecast-fixture",
            "observation_source_id": "observation-fixture"}
        self.base = f"/api/applications/{APP}"

    def headers(self, role="reader", key=None):
        headers = {"Authorization": "Bearer " + self.tokens[role]}
        if key:
            headers["Idempotency-Key"] = key
        return headers

    def preview(self, payload=None):
        response = self.client.post(self.base + "/prospective-preview",
            json=self.payload if payload is None else payload, headers=self.headers())
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def registration(self, preview):
        return {**preview["proposal"], "expected_count": preview["checkpoint"]["count"],
            "expected_head": preview["checkpoint"]["head"],
            "expected_state_digest": preview["state_digest"],
            "expected_preview_digest": preview["preview_digest"]}

    def test_real_http_loop_freezes_forecast_then_learns_from_completed_outcome(self):
        original = self.store.verify()
        preview = self.preview()
        self.assertEqual(self.store.verify(), original)
        self.assertEqual(preview["prediction"]["trained_on_count"], 0)
        body = self.registration(preview)
        registered = self.client.post(self.base + "/predictions", json=body,
            headers=self.headers("operator", "prediction-1"))
        self.assertEqual(registered.status_code, 201, registered.text)
        prediction = registered.json()["prediction"]
        self.assertEqual(datetime.fromisoformat(prediction["created_at"]), datetime.fromisoformat(self.now))
        self.assertEqual(prediction["baseline"], "100")
        self.assertEqual(prediction["adaptive"], "100")
        self.now = "2026-12-17T11:00:00Z"
        completed = self.client.post(f"/api/predictions/{prediction['id']}/outcome",
            json={"observation": "110", "observed_at": "2026-12-17T10:30:00Z",
                  "source_id": "observation-fixture"}, headers=self.headers("operator", "outcome-1"))
        self.assertEqual(completed.status_code, 201, completed.text)
        self.assertEqual(completed.json()["prediction"]["adaptive"], "100")
        self.now = "2026-12-17T11:00:01Z"
        future = self.preview({**self.payload, "target_at": "2026-12-17T12:00:00Z"})
        self.assertEqual(future["prediction"]["trained_on_count"], 1)
        self.assertEqual(future["prediction"]["adaptive"], "102")
        report = self.client.get(self.base + "/prospective-report", headers=self.headers())
        self.assertEqual(report.status_code, 200, report.text)
        self.assertEqual(report.json()["counts"]["completed"], 1)
        self.assertEqual(report.json()["counts"]["pending"], 0)
        self.assertEqual(report.json()["groups"][0]["metrics"]["baseline"], "10")
        self.assertEqual(report.json()["field_validation"], "not_established")
        self.assertTrue(self.store.verify()["ok"])

    def test_reader_can_preview_and_export_but_cannot_register_or_complete(self):
        self.assertEqual(self.client.get(self.base + "/prospective-report").status_code, 401)
        self.assertEqual(self.client.post(self.base + "/prospective-preview", json=self.payload).status_code, 401)
        registration = self.registration(self.preview())
        checkpoint = self.store.verify()
        denied = self.client.post(self.base + "/predictions", json=registration,
            headers=self.headers("reader", "forbidden"))
        self.assertEqual(denied.status_code, 403)
        denied = self.client.post("/api/predictions/missing/outcome",
            json={"observation": "1", "observed_at": self.now, "source_id": "observation-fixture"},
            headers=self.headers("reader", "forbidden-outcome"))
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.store.verify(), checkpoint)

    def test_uncertain_registration_retry_recovers_locked_prediction_after_time_and_ledger_change(self):
        body = self.registration(self.preview())
        first = self.client.post(self.base + "/predictions", json=body,
            headers=self.headers("operator", "recoverable"))
        self.assertEqual(first.status_code, 201, first.text)
        self.now = "2026-12-18T09:00:00Z"
        self.store.add_source({"id": "later-source", "kind": "fixture", "reference": "synthetic:later"}, "admin")
        before = self.store.verify()
        replay = self.client.post(self.base + "/predictions", json=body,
            headers=self.headers("operator", "recoverable"))
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertTrue(replay.json()["replayed"])
        self.assertEqual(replay.json()["prediction"]["id"], first.json()["prediction"]["id"])
        self.assertEqual(self.store.verify(), before)
        changed = {**body, "baseline": "101"}
        conflict = self.client.post(self.base + "/predictions", json=changed,
            headers=self.headers("operator", "recoverable"))
        self.assertEqual(conflict.status_code, 409, conflict.text)

    def test_schema_rejects_lossy_values_server_time_injection_and_missing_request_key(self):
        for change in ({"baseline": 1.5}, {"min_history": True}, {"created_at": self.now},
                       {"data_mode": "observational"}, {"target_at": None}):
            with self.subTest(change=change):
                result = self.client.post(self.base + "/prospective-preview",
                    json={**self.payload, **change}, headers=self.headers())
                self.assertEqual(result.status_code, 422, result.text)
        body = self.registration(self.preview())
        result = self.client.post(self.base + "/predictions", json=body, headers=self.headers("operator"))
        self.assertEqual(result.status_code, 422, result.text)

    def test_stale_checkpoint_and_changed_config_cannot_commit_an_unreviewed_model(self):
        body = self.registration(self.preview())
        changed = {**body, "learning_rate": "0.5"}
        result = self.client.post(self.base + "/predictions", json=changed,
            headers=self.headers("operator", "wrong-config"))
        self.assertEqual(result.status_code, 409, result.text)
        changed = {**body, "baseline": "101"}
        result = self.client.post(self.base + "/predictions", json=changed,
            headers=self.headers("operator", "changed-baseline"))
        self.assertEqual(result.status_code, 409, result.text)
        self.store.add_source({"id": "intervening", "kind": "fixture", "reference": "synthetic:intervening"}, "admin")
        result = self.client.post(self.base + "/predictions", json=body,
            headers=self.headers("operator", "stale-snapshot"))
        self.assertEqual(result.status_code, 409, result.text)

    def test_report_integrity_failure_returns_safe_diagnostic_without_predictions(self):
        body = self.registration(self.preview())
        result = self.client.post(self.base + "/predictions", json=body,
            headers=self.headers("operator", "tamper-fixture"))
        self.assertEqual(result.status_code, 201, result.text)
        with sqlite3.connect(self.path) as connection:
            connection.execute("DROP TRIGGER audit_events_no_update")
            connection.execute("UPDATE audit_events SET data=? WHERE seq=(SELECT MAX(seq) FROM audit_events)",
                               ('{"private":"do-not-echo-evidence"}',))
        report = self.client.get(self.base + "/prospective-report", headers=self.headers())
        self.assertEqual(report.status_code, 503, report.text)
        self.assertNotIn("do-not-echo-evidence", report.text)
        self.assertNotIn("predictions", report.json())


if __name__ == "__main__":
    unittest.main()
