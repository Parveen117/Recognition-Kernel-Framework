"""HTTP, deployment configuration and real ingestion workflow regressions."""

import asyncio
import csv
import io
import json
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from .api import RequestBoundary, create_app
from .config import ConfigurationError, Settings
from .__main__ import main
from .store import Store
from .test_contracts import NOW, sample_case, valid_examples


class HTTPWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tokens = {role: secrets.token_urlsafe(32) for role in ("admin", "operator", "reader")}
        self.settings = Settings(Path(self.tmp.name) / "records.sqlite3", self.tokens, ("testserver",))
        self.app = create_app(self.settings)
        self.client = self.enterContext(TestClient(self.app))

    def headers(self, role="admin", **extra):
        return {"Authorization": "Bearer " + self.tokens[role], **extra}

    def prepare(self):
        profile = {"id": "sum-policy-v1", "app_id": "ai.sum_reconciliation", "name": "Measured totals", "policy": {"unit": "count"}}
        response = self.client.post("/api/profiles", json=profile, headers=self.headers())
        self.assertEqual(response.status_code, 201, response.text)
        source = {"id": "source-1", "kind": "report", "reference": "local-record-001", "subject": "batch-1"}
        response = self.client.post("/api/sources", json=source, headers=self.headers())
        self.assertEqual(response.status_code, 201, response.text)

    def payload(self, **changes):
        result = {
            "app_id": "ai.sum_reconciliation", "profile_id": "sum-policy-v1", "subject": "batch-1",
            "occurred_at": "2020-01-01T12:00:00Z", "sources": ["source-1"],
            "inputs": {"reported_total": "0.3", "terms": ["0.1", "0.2"], "unit": "count", "calculation_id": "calc-1"},
        }
        result.update(changes)
        return result

    def ingest(self, payload=None, key="request-1", role="operator"):
        return self.client.post("/api/records", json=payload or self.payload(), headers=self.headers(role, **{"Idempotency-Key": key}))

    def test_catalog_and_evidence_are_authenticated(self):
        for path in ("/api/catalog", "/api/records", "/api/profiles", "/api/sources", "/api/summary", "/api/audit", "/api/openapi.json"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)
        response = self.client.get("/api/catalog", headers=self.headers("reader"))
        self.assertEqual(response.status_code, 200)
        entries = response.json()["applications"]
        self.assertEqual(len(entries), 30)
        self.assertEqual(response.json()["contract_version"], entries[0]["contract_version"])
        self.assertEqual(len({entry["id"] for entry in entries}), 30)
        self.assertIn("grid.warning_outcome", {entry["id"] for entry in entries})

    def test_roles_control_mutations_and_exports(self):
        self.prepare()
        self.assertEqual(self.ingest(role="reader").status_code, 403)
        self.assertEqual(self.client.post("/api/profiles", json={"id": "new", "app_id": "ai.sum_reconciliation", "name": "N", "policy": {"unit": "count"}}, headers=self.headers("operator")).status_code, 403)
        self.assertEqual(self.client.get("/api/export", headers=self.headers("reader")).status_code, 403)
        response = self.ingest()
        self.assertEqual(response.status_code, 201, response.text)
        record_id = response.json()["record"]["id"]
        review = self.client.post(f"/api/records/{record_id}/review", json={"decision": "acknowledged", "note": "Operator inspected the readings."}, headers=self.headers("operator"))
        self.assertEqual(review.status_code, 201, review.text)
        self.assertEqual(review.json()["actor"], "operator")

    def test_exact_decimal_arithmetic_and_idempotent_retries(self):
        self.prepare()
        first = self.ingest()
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(first.json()["record"]["result"]["status"], "accepted")
        repeated = self.ingest()
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertTrue(repeated.json()["replayed"])
        self.assertEqual(first.json()["record"]["id"], repeated.json()["record"]["id"])
        changed = self.payload()
        changed["inputs"]["reported_total"] = "0.4"
        self.assertEqual(self.ingest(changed).status_code, 409)
        self.assertEqual(self.client.get("/api/records", headers=self.headers()).json()["total"], 1)

    def test_invalid_batch_rolls_back_earlier_valid_rows(self):
        self.prepare()
        before = self.client.get("/api/audit", headers=self.headers()).json()
        invalid = self.payload()
        invalid["inputs"]["reported_total"] = True
        response = self.client.post("/api/batch", json={"items": [
            {"request_id": "batch-a", "payload": self.payload()},
            {"request_id": "batch-b", "payload": invalid},
        ]}, headers=self.headers("operator"))
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(response.json()["error"]["code"], "invalid_number")
        self.assertEqual(self.client.get("/api/records", headers=self.headers()).json()["total"], 0)
        after = self.client.get("/api/audit", headers=self.headers()).json()
        self.assertEqual((before["count"], before["head"]), (after["count"], after["head"]))

    def csv_data(self, inputs=None):
        output = io.StringIO(newline="")
        columns = ["request_id", "app_id", "profile_id", "subject", "occurred_at", "sources_json", "inputs_json"]
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        payload = self.payload()
        writer.writerow({"request_id": "csv-1", "app_id": payload["app_id"], "profile_id": payload["profile_id"],
                         "subject": payload["subject"], "occurred_at": payload["occurred_at"],
                         "sources_json": json.dumps(payload["sources"]), "inputs_json": inputs or json.dumps(payload["inputs"])})
        return output.getvalue()

    def test_csv_import_uses_the_same_contract_and_idempotency(self):
        self.prepare()
        headers = self.headers("operator", **{"Content-Type": "text/csv"})
        response = self.client.post("/api/import/csv", content=self.csv_data(), headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["items"][0]["replayed"])
        response = self.client.post("/api/import/csv", content=self.csv_data(), headers=headers)
        self.assertTrue(response.json()["items"][0]["replayed"])
        malformed = self.csv_data('{"reported_total":NaN}')
        self.assertEqual(self.client.post("/api/import/csv", content=malformed, headers=headers).status_code, 422)
        self.assertEqual(self.client.get("/api/records", headers=self.headers()).json()["total"], 1)

    def test_credentials_and_submitted_input_are_not_echoed_in_errors(self):
        private_text = "private-fixture-do-not-echo"
        response = self.client.post("/api/records", json={"unexpected": private_text}, headers=self.headers("operator", **{"Idempotency-Key": "bad"}))
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(private_text, response.text)
        self.assertNotIn(self.tokens["operator"], response.text)
        invalid = self.client.get("/api/session", headers={"Authorization": "Bearer " + private_text})
        self.assertEqual(invalid.status_code, 401)
        self.assertNotIn(private_text, invalid.text)

    def test_nonfinite_duplicate_key_and_wrong_content_type_rejected(self):
        headers = self.headers(**{"Content-Type": "application/json"})
        for value in ('{"x":NaN}', '{"x":Infinity}', '{"x":1e999}', '{"x":1,"x":2}'):
            with self.subTest(value=value):
                self.assertEqual(self.client.post("/api/batch", content=value, headers=headers).status_code, 422)
        self.assertEqual(self.client.post("/api/batch", content="{}", headers=self.headers(**{"Content-Type": "text/plain"})).status_code, 415)

    def test_declared_and_streamed_body_limits(self):
        headers = self.headers(**{"Content-Type": "application/json"})
        large = b" " * (self.settings.max_body_bytes + 1)
        self.assertEqual(self.client.post("/api/batch", content=large, headers=headers).status_code, 413)
        def chunks():
            yield large[:2000]
            yield large[2000:]
        self.assertEqual(self.client.post("/api/batch", content=chunks(), headers=headers).status_code, 413)

    def test_strict_fields_and_pagination(self):
        self.prepare()
        for change in ({"subject": "<script>"}, {"sources": []}, {"actor": "admin"}, {"schema_version": 99}):
            with self.subTest(change=change):
                self.assertEqual(self.ingest(self.payload(**change)).status_code, 422)
        for query in ("limit=0", "limit=10000", "offset=-1", "status=certified"):
            self.assertEqual(self.client.get("/api/records?" + query, headers=self.headers()).status_code, 422)

    def test_restart_preserves_records_reviews_and_checkpoint(self):
        self.prepare()
        created = self.ingest().json()["record"]
        response = self.client.post(f'/api/records/{created["id"]}/review', json={"decision": "resolved", "note": "Reviewed supplied source."}, headers=self.headers("operator"))
        self.assertEqual(response.status_code, 201)
        before = self.client.get("/api/audit", headers=self.headers()).json()
        with TestClient(create_app(self.settings)) as restarted:
            record = restarted.get(f'/api/records/{created["id"]}', headers=self.headers()).json()
            self.assertEqual(record["result"], created["result"])
            self.assertEqual(record["review"]["decision"], "resolved")
            after = restarted.get("/api/audit", headers=self.headers()).json()
            self.assertTrue(after["ok"])
            self.assertEqual((before["count"], before["head"]), (after["count"], after["head"]))
            exported = restarted.get("/api/export", headers=self.headers())
            self.assertEqual(exported.status_code, 200)
            for token in self.tokens.values():
                self.assertNotIn(token, exported.text)

    def test_public_shell_has_security_headers_but_no_evidence(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        self.assertEqual(self.client.get("/readyz").status_code, 200)
        self.assertEqual(self.client.get("/", headers={"Host": "unconfigured.example"}).status_code, 400)
        for token in self.tokens.values():
            self.assertNotIn(token, response.text)


class ConfigurationTests(unittest.TestCase):
    def test_missing_credentials_and_unsafe_host_configuration_fail_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()
        token = secrets.token_urlsafe(32)
        for tokens, hosts in (({"admin": "short"}, ("localhost",)), ({"admin": token, "operator": token}, ("localhost",)), ({"admin": token}, ("*",))):
            with self.subTest(hosts=hosts):
                with self.assertRaises(ConfigurationError):
                    Settings(Path("/tmp/config-test.sqlite3"), tokens, hosts)

    def test_private_secret_initialization_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "credentials"
            with patch("sys.stdout", new_callable=io.StringIO) as output:
                self.assertEqual(main(["init-secrets", "--directory", str(folder)]), 0)
            values = [(folder / (role + "_token")).read_text().strip() for role in ("admin", "operator", "reader")]
            self.assertEqual(len(set(values)), 3)
            for value in values:
                self.assertNotIn(value, output.getvalue())
            self.assertEqual((folder.stat().st_mode & 0o777), 0o700)
            self.assertEqual(((folder / "runtime.env").stat().st_mode & 0o777), 0o600)
            with patch("sys.stderr", new_callable=io.StringIO):
                self.assertEqual(main(["init-secrets", "--directory", str(folder)]), 2)
            self.assertEqual(values[0], (folder / "admin_token").read_text().strip())

    def test_verifier_does_not_create_a_missing_database(self):
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "missing.sqlite3"
            with patch("sys.stderr", new_callable=io.StringIO):
                self.assertEqual(main(["verify", "--db", str(database)]), 2)
            self.assertFalse(database.exists())


class RequestDeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def test_stalled_body_frees_the_request_without_reaching_the_app(self):
        responses = []
        async def unreachable(scope, receive, send):
            self.fail("A stalled body must not reach the application.")
        async def stalled():
            await asyncio.sleep(1)
            return {"type": "http.request", "body": b"{}", "more_body": False}
        async def capture(message):
            responses.append(message)
        boundary = RequestBoundary(unreachable, 1024, body_timeout_seconds=0.01)
        await boundary({"type": "http", "method": "POST", "path": "/api/batch", "headers": [(b"content-type", b"application/json")]}, stalled, capture)
        self.assertEqual(responses[0]["status"], 408)
        self.assertIn(b"body_timeout", responses[1]["body"])


class FullCatalogHTTPTests(unittest.TestCase):
    def test_all_thirty_contracts_ingest_atomically_through_the_public_api(self):
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "catalog.sqlite3"
            token = secrets.token_urlsafe(32)
            settings = Settings(database, {"admin": token}, ("testserver",))
            store = Store(database, clock=lambda: NOW)
            headers = {"Authorization": "Bearer " + token}
            with TestClient(create_app(settings, store=store)) as client:
                _, _, context = sample_case()
                for source in context["sources"].values():
                    clean = {key: value for key, value in source.items() if key not in {"created_at", "actor"}}
                    response = client.post("/api/sources", json=clean, headers=headers)
                    self.assertEqual(response.status_code, 201, response.text)
                items = []
                cases = valid_examples()
                for index, app_id in enumerate(cases, 1):
                    envelope, profile, _ = sample_case(app_id)
                    profile["id"] = envelope["profile_id"] = f"profile-{index}"
                    response = client.post("/api/profiles", json=profile, headers=headers)
                    self.assertEqual(response.status_code, 201, response.text)
                    items.append({"request_id": f"full-catalog-{index}", "payload": envelope})
                response = client.post("/api/batch", json={"items": items}, headers=headers)
                self.assertEqual(response.status_code, 200, response.text)
                records = [item["record"] for item in response.json()["items"]]
                self.assertEqual(len(records), 30)
                for record in records:
                    self.assertEqual(record["result"]["status"], cases[record["app_id"]]["expected_status"])
                self.assertEqual(client.get("/api/summary", headers=headers).json()["records"], 30)
                self.assertTrue(client.get("/api/audit", headers=headers).json()["ok"])


if __name__ == "__main__":
    unittest.main()
