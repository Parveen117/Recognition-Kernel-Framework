"""Real HTTP/storage controls for all thirty application workflows.

Fixtures are synthetic; these tests establish transport, persistence and report
semantics. They do not estimate performance on a field population.
"""

from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from .api import create_app
from .config import Settings
from .contracts import catalog
from .store import Store
from .test_application_csv import csv_row, csv_text
from .test_contracts import NOW, sample_case, valid_examples


class ApplicationWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "evidence.sqlite3"
        self.now = "2026-12-16T10:00:00Z"
        self.store = Store(self.path, clock=lambda: self.now)
        self.tokens = {role: secrets.token_urlsafe(32) for role in ("admin", "operator", "reader")}
        self.client = self.enterContext(TestClient(create_app(
            Settings(self.path, self.tokens, ("testserver",)), store=self.store)))
        _, _, context = sample_case()
        for source in context["sources"].values():
            self.store.add_source({key: value for key, value in source.items()
                                   if key not in {"created_at", "actor"}}, "admin")
        self.now = NOW

    def headers(self, role="reader", **extra):
        return {"Authorization": "Bearer " + self.tokens[role], **extra}

    def prepare(self, app_id):
        envelope, profile, _ = sample_case(app_id)
        profile_id = "policy-" + app_id
        profile["id"] = profile_id
        self.store.add_profile(profile, "admin")
        row = csv_row(app_id, request_id="request-" + app_id)
        row["profile_id"] = profile_id
        return row

    def upload(self, app_id, rows, operation="preview", role="operator", raw=None):
        return self.client.post(f"/api/applications/{app_id}/{operation}/csv",
            content=csv_text(app_id, rows) if raw is None else raw,
            headers=self.headers(role, **{"Content-Type": "text/csv"}))

    def report(self, app_id, **params):
        response = self.client.get(f"/api/applications/{app_id}/report",
                                   params=params, headers=self.headers())
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_all_thirty_templates_preview_import_retry_and_report(self):
        for descriptor in catalog():
            app_id = descriptor["id"]
            with self.subTest(app=app_id):
                row = self.prepare(app_id)
                base = f"/api/applications/{app_id}"
                schema = self.client.get(base + "/csv-schema", headers=self.headers())
                template = self.client.get(base + "/template.csv", headers=self.headers())
                self.assertEqual(schema.status_code, 200, schema.text)
                self.assertEqual(template.status_code, 200, template.text)
                self.assertEqual(list(csv.reader(io.StringIO(template.text))),
                    [[column["name"] for column in schema.json()["columns"]]])
                self.assertIn("attachment", template.headers["content-disposition"])
                before = self.store.export()
                preview = self.upload(app_id, [row])
                self.assertEqual(preview.status_code, 200, preview.text)
                planned = preview.json()
                self.assertTrue(planned["preview"])
                self.assertEqual(planned["rows"][0]["row"], 2)
                self.assertNotIn("record", planned["rows"][0])
                self.assertEqual(self.store.export(), before)
                response = self.upload(app_id, [row], "import")
                self.assertEqual(response.status_code, 200, response.text)
                actual = response.json()["items"][0]
                self.assertFalse(actual["replayed"])
                self.assertEqual(actual["record"]["result"], planned["rows"][0]["result"])
                status = valid_examples()[app_id]["expected_status"]
                self.assertEqual(actual["record"]["result"]["status"], status)
                checkpoint = self.store.verify()
                repeated = self.upload(app_id, [row], "import")
                self.assertEqual(repeated.status_code, 200, repeated.text)
                self.assertTrue(repeated.json()["items"][0]["replayed"])
                replay_preview = self.upload(app_id, [row])
                self.assertTrue(replay_preview.json()["rows"][0]["replayed"])
                self.assertEqual(self.store.verify(), checkpoint)
                report = self.report(app_id)
                self.assertEqual(report["scope"], "uploaded_records")
                self.assertEqual(report["population_coverage"], "unknown")
                self.assertEqual(report["checkpoint"], {key: checkpoint[key] for key in ("count", "head")})
                self.assertEqual(report["counts"]["current"], 1)
                self.assertEqual(report["counts"][status], 1)
                self.assertEqual(len(report["groups"]), 1)

    def test_batch_preview_respects_order_without_consuming_sequence(self):
        app_id = "security.issuer_sequence"
        first = self.prepare(app_id)
        first["sequence"] = "8"
        second = dict(first, request_id="second", sequence="9")
        before_bytes = self.path.read_bytes()
        before = self.store.verify()
        preview = self.upload(app_id, [first, second])
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual([row["result"]["metrics"]["expected_sequence"] for row in preview.json()["rows"]], [8, 9])
        self.assertEqual(preview.json()["summary"]["accepted"], 2)
        self.assertEqual(self.store.verify(), before)
        self.assertEqual(self.path.read_bytes(), before_bytes)
        self.assertFalse(Path(str(self.path) + "-journal").exists())
        imported = self.upload(app_id, [first, second], "import")
        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertEqual([item["record"]["result"]["status"] for item in imported.json()["items"]], ["accepted", "accepted"])
        self.assertEqual(self.store.verify()["count"], before["count"] + 2)

    def test_import_rechecks_history_after_preview(self):
        app_id = "finance.duplicate_transaction_id"
        row = self.prepare(app_id)
        preview = self.upload(app_id, [row])
        self.assertEqual(preview.json()["summary"]["accepted"], 1)
        intervening = dict(row, request_id="intervening")
        self.assertEqual(self.upload(app_id, [intervening], "import").status_code, 200)
        committed = self.upload(app_id, [row], "import")
        self.assertEqual(committed.status_code, 200, committed.text)
        self.assertEqual(committed.json()["items"][0]["record"]["result"]["status"], "needs_review")
        self.assertEqual(self.report(app_id)["counts"]["needs_review"], 1)

    def test_later_invalid_row_has_safe_diagnostic_and_no_partial_write(self):
        app_id = "ai.sum_reconciliation"
        row = self.prepare(app_id)
        second = dict(row, request_id="second", sources_json='["private-source-identifier"]')
        before = self.store.export()
        for operation in ("preview", "import"):
            with self.subTest(operation=operation):
                failed = self.upload(app_id, [row, second], operation)
                self.assertEqual(failed.status_code, 422, failed.text)
                self.assertNotIn("private-source-identifier", failed.text)
                self.assertEqual(failed.json()["error"]["code"], "source_not_registered")
                self.assertEqual(failed.json()["error"]["row"], 3)
                self.assertEqual(self.store.export(), before)
        self.assertFalse(self.upload(app_id, [row], "import").json()["items"][0]["replayed"])

    def test_exact_numbers_survive_http_and_persisted_record(self):
        app_id = "ai.sum_reconciliation"
        row = self.prepare(app_id)
        row.update(reported_total="9007199254740993.3", terms='[9007199254740993,0.1,0.2]')
        preview = self.upload(app_id, [row])
        self.assertEqual(preview.status_code, 200, preview.text)
        result = preview.json()["rows"][0]["result"]
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["metrics"]["computed_total"], "9007199254740993.3")
        saved = self.upload(app_id, [row], "import").json()["items"][0]["record"]
        self.assertEqual(saved["inputs"]["terms"], [9007199254740993, "0.1", "0.2"])
        self.assertEqual(Store(self.path).get_record(saved["id"])["result"], result)

    def test_pending_completion_and_review_counts_keep_unknown_separate(self):
        app_id = "grid.warning_outcome"
        self.now = "2026-12-16T11:50:00Z"
        complete = self.prepare(app_id)
        pending = dict(complete, occurred_at="2026-12-16T11:50:00Z", observation="",
                       observed_at="", observation_complete="false")
        self.now = "2026-12-16T11:50:00Z"
        preview = self.upload(app_id, [pending])
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()["summary"]["insufficient_evidence"], 1)
        original = self.upload(app_id, [pending], "import").json()["items"][0]["record"]
        self.assertIsNone(original["inputs"]["observation"])
        self.assertIsNone(original["inputs"]["observed_at"])
        report = self.report(app_id)
        self.assertEqual(report["counts"]["pending"], 1)
        self.assertEqual(report["counts"]["insufficient_evidence"], 1)
        self.assertEqual(report["counts"]["accepted"], 0)
        self.now = NOW
        complete.update(request_id="completion", supersedes=original["id"])
        response = self.upload(app_id, [complete], "import")
        self.assertEqual(response.status_code, 200, response.text)
        current = response.json()["items"][0]["record"]
        review = self.client.post(f'/api/records/{current["id"]}/review',
            json={"decision": "resolved", "note": "Synthetic fixture inspected."}, headers=self.headers("operator"))
        self.assertEqual(review.status_code, 201, review.text)
        report = self.report(app_id, start="2026-12-16T13:00:00Z", end="2026-12-16T14:00:00Z")
        self.assertEqual(report["counts"]["retained"], 2)
        self.assertEqual(report["counts"]["superseded"], 1)
        self.assertEqual(report["counts"]["current"], 1)
        self.assertEqual(report["counts"]["pending"], 0)
        self.assertEqual(report["counts"]["needs_review"], 1)
        self.assertEqual(report["counts"]["reviewed"], 1)
        self.assertEqual(report["counts"]["unreviewed_needs_review"], 0)
        self.assertEqual(self.report(app_id, end="2026-12-16T13:05:00Z")["counts"]["current"], 0)

    def test_missing_input_import_is_insufficient_in_report(self):
        app_id = "food.cold_chain_excursion"
        row = self.prepare(app_id)
        row["excursion_minutes"] = ""
        response = self.upload(app_id, [row], "import")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["items"][0]["record"]["result"]["status"], "insufficient_evidence")
        report = self.report(app_id)
        self.assertEqual(report["counts"]["insufficient_evidence"], 1)
        self.assertEqual(report["counts"]["other_insufficient"], 1)
        self.assertEqual(report["counts"]["pending"], 0)

    def test_new_routes_preserve_auth_roles_media_and_body_boundaries(self):
        app_id = "ai.sum_reconciliation"
        row = self.prepare(app_id)
        for suffix in ("csv-schema", "template.csv", "report"):
            response = self.client.get(f"/api/applications/{app_id}/{suffix}")
            self.assertEqual(response.status_code, 401, response.text)
        for operation in ("preview", "import"):
            with self.subTest(operation=operation):
                self.assertEqual(self.upload(app_id, [row], operation, role="reader").status_code, 403)
                url = f"/api/applications/{app_id}/{operation}/csv"
                self.assertEqual(self.client.post(url, content=csv_text(app_id, [row]),
                    headers={"Content-Type": "text/csv"}).status_code, 401)
                self.assertEqual(self.client.post(url, json={}, headers=self.headers("operator")).status_code, 415)
                self.assertEqual(self.upload(app_id, [], operation, raw="x" * 1_048_577).status_code, 413)
        response = self.client.get(f"/api/applications/{app_id}/report", headers=self.headers())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("attachment", response.headers["content-disposition"])

    def test_duplicate_ids_invalid_filters_and_unknown_app_are_safe(self):
        app_id = "ai.sum_reconciliation"
        row = self.prepare(app_id)
        before = self.store.verify()
        response = self.upload(app_id, [row, deepcopy(row)])
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "duplicate_request_id")
        self.assertEqual(response.json()["error"]["row"], 3)
        self.assertEqual(self.store.verify(), before)
        for params in ({"start": "private-filter-value"}, {"end": "2026-12-16T13:00:00"},
                       {"start": NOW, "end": NOW}, {"profile_id": "unknown-policy"}):
            with self.subTest(params=params):
                response = self.client.get(f"/api/applications/{app_id}/report", params=params, headers=self.headers())
                self.assertEqual(response.status_code, 422, response.text)
                self.assertNotIn("private-filter-value", response.text)
        for suffix in ("csv-schema", "template.csv", "report"):
            response = self.client.get("/api/applications/unregistered.application/" + suffix, headers=self.headers())
            self.assertEqual(response.status_code, 422, response.text)

    def test_preview_report_limits_and_ledger_integrity_fail_closed(self):
        app_id = "ai.sum_reconciliation"
        row = self.prepare(app_id)
        with patch("applications.recognition_ops.store.PREVIEW_DATABASE_LIMIT", 1):
            response = self.upload(app_id, [row])
            self.assertEqual(response.status_code, 413, response.text)
            self.assertEqual(response.json()["error"]["code"], "preview_database_limit")
        self.assertEqual(self.upload(app_id, [row], "import").status_code, 200)
        with patch("applications.recognition_ops.store.APPLICATION_REPORT_LIMIT", 0):
            response = self.client.get(f"/api/applications/{app_id}/report", headers=self.headers())
            self.assertEqual(response.status_code, 413, response.text)
        with sqlite3.connect(self.path) as connection:
            connection.execute("DROP TRIGGER records_no_update")
            connection.execute("UPDATE records SET status='accepted'")
        preview = self.upload(app_id, [row])
        report = self.client.get(f"/api/applications/{app_id}/report", headers=self.headers())
        for response in (preview, report):
            self.assertEqual(response.status_code, 503, response.text)
            self.assertEqual(response.json()["error"]["code"], "ledger_integrity_failed")
            self.assertNotIn("rows", response.json())
            self.assertNotIn("groups", response.json())


if __name__ == "__main__":
    unittest.main()
