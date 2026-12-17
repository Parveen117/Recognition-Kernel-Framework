"""Learning transport/storage checks using explicitly synthetic retained records."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from .api import create_app
from .config import Settings
from .contracts import evaluate
from .store import Store
from .test_contracts import NOW, sample_case


APP = "food_security.crop_forecast_error"


class LearningWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.path = self.directory / "evidence.sqlite3"
        self.store = Store(self.path, clock=lambda: NOW)
        self.tokens = {role: secrets.token_urlsafe(32) for role in ("admin", "operator", "reader")}
        self.client = self.enterContext(TestClient(create_app(
            Settings(self.path, self.tokens, ("testserver",)), store=self.store)))
        self.envelope, profile, context = sample_case(APP)
        self.store.add_profile(profile, "admin")
        self.store.add_source({key: value for key, value in context["sources"]["source-1"].items()
                               if key not in {"created_at", "actor"}}, "admin")
        self.ids = []
        for index in range(8):
            record = deepcopy(self.envelope)
            issued = datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(days=index)
            target = issued + timedelta(hours=1)
            observed = issued + timedelta(hours=2)
            stamp = lambda value: value.isoformat().replace("+00:00", "Z")
            record["occurred_at"] = stamp(observed)
            record["inputs"].update({"forecast_value": "100", "observed_value": "110",
                "prediction_issued_at": stamp(issued), "target_at": stamp(target),
                "observed_at": stamp(observed)})
            stored = self.store.ingest(record, "learning-fixture-" + str(index), "operator", evaluate)
            self.ids.append(stored["record"]["id"])

    def headers(self, role="reader"):
        return {"Authorization": "Bearer " + self.tokens[role]}

    def report(self, **params):
        response = self.client.get(f"/api/applications/{APP}/learning-report",
                                   params=params, headers=self.headers())
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def preview_payload(self, report):
        return {"group_id": report["groups"][0]["id"], "baseline": "100",
                "expected_count": report["checkpoint"]["count"],
                "expected_head": report["checkpoint"]["head"],
                "expected_state_digest": report["groups"][0]["state_digest"],
                "learning_rate": report["config"]["learning_rate"],
                "min_history": report["config"]["min_history"]}

    def test_authenticated_catalog_covers_thirty_with_seven_learning_contracts(self):
        self.assertEqual(self.client.get("/api/learning/catalog").status_code, 401)
        response = self.client.get("/api/learning/catalog", headers=self.headers())
        self.assertEqual(response.status_code, 200)
        entries = response.json()["applications"]
        self.assertEqual(len(entries), 30)
        self.assertEqual(sum(entry["supported"] for entry in entries), 7)
        unsupported = self.client.get("/api/applications/ai.sum_reconciliation/learning-report",
                                       headers=self.headers())
        self.assertEqual(unsupported.status_code, 200, unsupported.text)
        self.assertFalse(unsupported.json()["eligibility"]["supported"])
        self.assertEqual(unsupported.json()["groups"], [])

    def test_historical_report_and_next_estimate_preserve_database_and_rules(self):
        before = self.path.read_bytes()
        profiles = self.store.list_profiles()
        checkpoint = self.store.verify()
        report = self.report()
        self.assertEqual(report["mode"], "historical_replay")
        self.assertEqual(report["counts"]["current"], 8)
        group = report["groups"][0]
        self.assertEqual(group["counts"]["scored"], 3)
        self.assertEqual(group["metrics"]["comparison"], "improved")
        self.assertEqual(Decimal(group["metrics"]["baseline"]), Decimal(10))
        self.assertGreater(Decimal(group["metrics"]["difference"]), 0)
        response = self.client.post(f"/api/applications/{APP}/learning-preview",
                                     json=self.preview_payload(report), headers=self.headers())
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertTrue(result["preview"])
        self.assertEqual(result["checkpoint"], report["checkpoint"])
        self.assertEqual(result["prediction"]["state_digest"], group["state_digest"])
        self.assertGreater(Decimal(result["prediction"]["adaptive"]), Decimal(100))
        self.assertLessEqual(Decimal(result["prediction"]["adaptive"]), Decimal(110))
        self.assertEqual(self.store.verify(), checkpoint)
        self.assertEqual(self.store.list_profiles(), profiles)
        self.assertEqual(self.path.read_bytes(), before)

    def test_new_retained_event_invalidates_a_reviewed_preview(self):
        report = self.report()
        self.store.review_record(self.ids[0], "acknowledged", "Synthetic workflow test.", "operator")
        response = self.client.post(f"/api/applications/{APP}/learning-preview",
                                     json=self.preview_payload(report), headers=self.headers())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "learning_checkpoint_changed")

    def test_preview_rejects_unreviewed_group_and_lossy_input_types(self):
        payload = self.preview_payload(self.report())
        route = f"/api/applications/{APP}/learning-preview"
        self.assertEqual(self.client.post(route, json=payload).status_code, 401)
        for changes in ({"group_id": "0" * 64}, {"baseline": 100.0},
                        {"baseline": True}, {"min_history": True},
                        {"learning_rate": "0"}, {"expected_count": True}):
            with self.subTest(changes=changes):
                response = self.client.post(route, json={**payload, **changes}, headers=self.headers())
                self.assertEqual(response.status_code, 422, response.text)

    def test_preview_binds_the_reviewed_model_as_well_as_ledger(self):
        report = self.report(learning_rate="0.5")
        payload = self.preview_payload(report)
        payload["learning_rate"] = "0.2"
        response = self.client.post(f"/api/applications/{APP}/learning-preview",
                                     json=payload, headers=self.headers())
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["error"]["code"], "learning_state_changed")

    def test_learning_filters_and_options_have_safe_validation(self):
        route = f"/api/applications/{APP}/learning-report"
        self.assertEqual(self.client.get(route).status_code, 401)
        for params in ({"learning_rate": "0"}, {"learning_rate": "nan"},
                       {"min_history": "-1"}, {"min_history": "1001"},
                       {"profile_id": "missing-profile"}):
            with self.subTest(params=params):
                response = self.client.get(route, params=params, headers=self.headers())
                self.assertEqual(response.status_code, 422, response.text)

    def test_integrity_failure_cannot_produce_a_learning_score(self):
        with sqlite3.connect(self.path) as connection:
            # Simulate an offline database owner bypassing the normal write guard.
            connection.execute("DROP TRIGGER records_no_update")
            connection.execute("UPDATE records SET data=? WHERE id=?", ('{"private":"never-echo-this"}', self.ids[0]))
        response = self.client.get(f"/api/applications/{APP}/learning-report", headers=self.headers())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("never-echo-this", response.text)
        self.assertNotIn("groups", response.json())

    def test_cli_export_is_private_and_refuses_overwrite(self):
        from .__main__ import main
        output = self.directory / "learning.json"
        args = ["learning-report", "--db", str(self.path), "--app-id", APP, "--output", str(output)]
        before = self.store.verify()
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 0)
        self.assertNotIn("asset-1", stdout.getvalue())
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        data = json.loads(output.read_text())
        self.assertEqual(data["mode"], "historical_replay")
        original = output.read_bytes()
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 2)
        self.assertEqual(output.read_bytes(), original)
        self.assertEqual(self.store.verify(), before)

    def test_cli_cannot_initialize_or_overwrite_a_database(self):
        from .__main__ import main
        missing = self.directory / "missing.sqlite3"
        output = self.directory / "missing-report.json"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            result = main(["learning-report", "--db", str(missing), "--app-id", APP, "--output", str(output)])
            self.assertEqual(result, 2)
            result = main(["learning-report", "--db", str(self.path), "--app-id", APP,
                           "--output", str(self.path)])
            self.assertEqual(result, 2)
        self.assertFalse(missing.exists())
        self.assertFalse(output.exists())
        self.assertTrue(self.store.verify()["ok"])


if __name__ == "__main__":
    unittest.main()
