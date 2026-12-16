"""Persistence, atomicity and integrity regressions using temporary databases."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest

from .contracts import evaluate
from .store import ConflictError, IntegrityError, NotFoundError, Store, StoreError, ValidationError


def storage_evaluator(envelope, profile, context):
    """A storage-unit stub; application correctness uses the real contracts below."""
    if envelope["inputs"].get("fail"):
        raise ValueError("Private diagnostic must never appear in a client error.")
    return {
        "contract_version": "store-test-1",
        "status": envelope["inputs"].get("status", "accepted"),
        "reason_codes": ["storage_test"],
        "metrics": {"previous": len(context["previous_records"]),
                    "sources": len(context["sources"]),
                    "outcome": envelope["inputs"].get("outcome", "pending")},
    }


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.now = "2026-12-16T10:00:00Z"
        self.store = Store(self.root / "private" / "evidence.sqlite3", clock=lambda: self.now)
        self.profile = self.store.add_profile(
            {"id": "sum-policy", "app_id": "ai.sum_reconciliation", "name": "Explicit sum policy",
             "policy": {"unit": "count"}}, "admin")
        self.source = self.store.add_source(
            {"id": "report-1", "kind": "report", "reference": "local:test-evidence",
             "subject": "subject-1"}, "admin")

    def payload(self, inputs=None, **updates):
        result = {"app_id": "ai.sum_reconciliation", "profile_id": "sum-policy",
                  "subject": "subject-1", "occurred_at": "2026-12-16T09:30:00Z",
                  "sources": ["report-1"], "inputs": inputs if inputs is not None else {
                      "reported_total": "0.3", "terms": ["0.1", "0.2"],
                      "unit": "count", "calculation_id": "calculation-1"}}
        result.update(updates)
        return result

    def ingest(self, key="request-1", inputs=None, evaluator=storage_evaluator, **updates):
        return self.store.ingest(self.payload(inputs, **updates), key, "operator", evaluator)

    def corrupt(self, table, statement, parameters=()):
        # Simulate an administrator changing a temporary database outside the API.
        with sqlite3.connect(self.store.path) as connection:
            connection.execute(f"DROP TRIGGER {table}_no_update")
            connection.execute(statement, parameters)

    def add_grid_profile(self):
        return self.store.add_profile(
            {"id": "grid-policy", "app_id": "grid.warning_outcome", "name": "Explicit warning policy",
             "policy": {"minimum_lead_seconds": 60, "max_observation_age_seconds": 86400}}, "admin")

    def test_private_new_paths_and_durable_connection_settings(self):
        self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.store.path.parent.stat().st_mode & 0o777, 0o700)
        with self.store._transaction() as connection:
            self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "delete")
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(connection.execute("PRAGMA synchronous").fetchone()[0], 2)
            self.assertEqual(connection.execute("PRAGMA busy_timeout").fetchone()[0], 5000)
        existing = self.root / "existing"
        existing.mkdir(mode=0o750)
        Store(existing / "new" / "nested" / "db.sqlite3")
        self.assertEqual(existing.stat().st_mode & 0o777, 0o750)
        self.assertEqual((existing / "new").stat().st_mode & 0o777, 0o700)
        self.assertEqual((existing / "new" / "nested").stat().st_mode & 0o777, 0o700)
        self.assertTrue(self.store.readiness())

    def test_real_decimal_contract_survives_restart_and_is_versioned(self):
        record = self.ingest(evaluator=evaluate)["record"]
        self.assertEqual(record["result"]["status"], "accepted")
        self.assertEqual(record["result"]["metrics"]["computed_total"], "0.3")
        self.assertEqual(record["result"]["contract_version"], "recognition-ops-1")
        self.assertEqual(record["actor"], "operator")
        self.assertEqual(record["request_id"], "request-1")
        self.assertIsNone(record["review"])
        restarted = Store(self.store.path)
        self.assertEqual(restarted.get_record(record["id"]), record)
        self.assertTrue(restarted.verify()["ok"])

    def test_idempotency_reuses_record_and_rejects_changed_payload(self):
        first = self.ingest()
        checkpoint = self.store.verify()
        reordered = dict(reversed(list(self.payload().items())))
        replay = self.store.ingest(reordered, "request-1", "admin", storage_evaluator)
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["record"], first["record"])
        self.assertEqual(self.store.verify(), checkpoint)
        with self.assertRaises(ConflictError) as error:
            self.ingest(inputs={"reported_total": "999"})
        self.assertEqual(error.exception.code, "idempotency_conflict")
        self.assertEqual(self.store.verify(), checkpoint)

    def test_atomic_batch_uses_prior_batch_history(self):
        items = [{"request_id": f"request-{number}", "payload": self.payload({"value": number})}
                 for number in range(2)]
        result = self.store.ingest_batch(items, "operator", storage_evaluator)
        self.assertEqual([item["record"]["result"]["metrics"]["previous"] for item in result], [0, 1])
        self.assertEqual([item["record"]["result"]["metrics"]["sources"] for item in result], [1, 1])
        self.assertEqual(self.store.verify()["count"], 4)
        self.assertTrue(self.store.verify()["ok"])

    def test_invalid_last_batch_item_rolls_back_every_entity_and_event(self):
        before = self.store.export()
        with self.assertRaises(ValidationError) as error:
            self.store.ingest_batch([
                {"request_id": "first", "payload": self.payload()},
                {"request_id": "last", "payload": self.payload({"fail": True})},
            ], "operator", storage_evaluator)
        self.assertNotIn("Private diagnostic", str(error.exception))
        self.assertEqual(self.store.export(), before)
        self.assertFalse(self.ingest(key="first")["replayed"])

    def test_batch_idempotency_conflict_rolls_back_and_identical_replay_does_not_append(self):
        before = self.store.verify()
        with self.assertRaises(ConflictError):
            self.store.ingest_batch([
                {"request_id": "same", "payload": self.payload({"value": 1})},
                {"request_id": "same", "payload": self.payload({"value": 2})},
            ], "operator", storage_evaluator)
        self.assertEqual(self.store.verify(), before)
        item = {"request_id": "same", "payload": self.payload()}
        result = self.store.ingest_batch([item, deepcopy(item)], "operator", storage_evaluator)
        self.assertEqual([value["replayed"] for value in result], [False, True])
        self.assertEqual(result[0]["record"]["id"], result[1]["record"]["id"])
        self.assertEqual(self.store.list_records()["total"], 1)

    def test_invalid_batch_shape_is_rejected_before_evaluation(self):
        calls = []
        def evaluator(*arguments):
            calls.append(arguments)
            return storage_evaluator(*arguments)
        for items in ([], [{"payload": self.payload(), "idempotency_key": "old-shape"}],
                      [{"request_id": "valid", "payload": self.payload()}, {"request_id": "missing"}]):
            with self.subTest(items=len(items)), self.assertRaises(ValidationError):
                self.store.ingest_batch(items, "operator", evaluator)
        self.assertEqual(calls, [])
        self.assertEqual(self.store.list_records()["total"], 0)

    def test_registry_and_profile_references_cannot_be_supplied_by_caller(self):
        with self.assertRaises(NotFoundError):
            self.ingest(profile_id="unknown-policy")
        with self.assertRaises(ValidationError):
            self.ingest(app_id="grid.warning_outcome")
        with self.assertRaises(ValidationError):
            self.ingest(sources=["unregistered"])
        with self.assertRaises(ValidationError):
            self.ingest(sources=["report-1", "report-1"])
        for field, value in (("actor", "admin"), ("result", {"status": "accepted"}),
                             ("context", {"sources": {}}), ("received_at", self.now)):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                self.ingest(**{field: value})
        self.assertEqual(self.store.verify()["count"], 2)

    def test_nonfinite_json_and_unversioned_evaluations_never_persist(self):
        for bad in (float("nan"), float("inf"), -float("inf"), {1: "non-string key"}):
            with self.subTest(bad=type(bad).__name__), self.assertRaises(ValidationError):
                self.ingest(inputs={"value": bad})
        def unversioned(*args):
            result = storage_evaluator(*args)
            result.pop("contract_version")
            return result
        with self.assertRaises(ValidationError):
            self.ingest(evaluator=unversioned)
        self.assertEqual(self.store.list_records()["total"], 0)

    def test_policy_validation_roles_and_immutable_database_guards(self):
        for role in ("reader", "operator", "reviewer", {"role": "admin"}):
            with self.subTest(role=str(type(role))), self.assertRaises(StoreError):
                self.store.add_source({"id": "source-2", "kind": "other", "reference": "local:test"}, role)
        with self.assertRaises(StoreError):
            self.store.ingest(self.payload(), "reader-write", "reader", storage_evaluator)
        with self.assertRaises(ValidationError):
            self.store.add_profile({"id": "bad-policy", "app_id": "ai.sum_reconciliation",
                                    "name": "Missing explicit unit", "policy": {}}, "admin")
        with self.assertRaises(ConflictError):
            self.store.add_profile({"id": "sum-policy", "app_id": "ai.sum_reconciliation",
                                    "name": "Replacement", "policy": {"unit": "count"}}, "admin")
        with sqlite3.connect(self.store.path) as connection:
            for table in ("profiles", "sources", "audit_events"):
                with self.subTest(table=table), self.assertRaises(sqlite3.IntegrityError):
                    connection.execute(f"DELETE FROM {table}")
        self.assertTrue(self.store.verify()["ok"])

    def test_reviews_are_append_only_and_do_not_rewrite_evidence_result(self):
        original = self.ingest(inputs={"status": "needs_review"})["record"]
        self.assertEqual(self.store.summary()["unreviewed"], 1)
        first = self.store.review_record(original["id"], "investigating", "Check the instrument.", "operator")
        last = self.store.review_record(original["id"], "resolved", "Separate inspection completed.", "admin")
        actual = self.store.get_record(original["id"])
        self.assertEqual(actual["review"], last)
        self.assertEqual(actual["result"], original["result"])
        self.assertEqual(self.store.summary()["unreviewed"], 0)
        self.assertEqual(self.store.export()["reviews"], [first, last])
        self.assertTrue(self.store.verify()["ok"])

    def test_list_filters_and_pagination_use_stored_results(self):
        self.ingest(key="a", inputs={"status": "accepted"})
        wanted = self.ingest(key="b", inputs={"status": "needs_review"})["record"]
        self.ingest(key="c", inputs={"status": "insufficient_evidence"})
        result = self.store.list_records(status="needs_review", subject="subject-1", app_id="ai.sum_reconciliation")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["id"], wanted["id"])
        self.assertEqual(len(self.store.list_records(limit=1, offset=1)["items"]), 1)
        self.assertEqual(self.store.list_records(limit=1, offset=20)["items"], [])
        for values in ({"limit": True}, {"offset": -1}, {"limit": 101}, {"app_id": "' OR 1=1 --"}):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                self.store.list_records(**values)

    def test_mutated_source_projection_blocks_further_writes(self):
        modified = {**self.source, "reference": "local:changed-without-audit"}
        self.corrupt("sources", "UPDATE sources SET data=? WHERE id=?",
                     (json.dumps(modified, sort_keys=True, separators=(",", ":")), self.source["id"]))
        result = self.store.verify()
        self.assertFalse(result["ok"])
        self.assertIn("projection_mismatch:sources", result["errors"])
        with self.assertRaises(IntegrityError):
            self.ingest()
        self.assertEqual(self.store.list_records()["total"], 0)

    def test_projection_comparison_distinguishes_zero_and_false(self):
        profile = self.add_grid_profile()
        profile["policy"]["minimum_lead_seconds"] = 0
        # Install the valid numeric-zero form in both audit and projection by
        # first creating a new profile through the public mutation method.
        self.store.add_profile({"id": "zero-policy", "app_id": "grid.warning_outcome",
                                "name": "Zero lead", "policy": profile["policy"]}, "admin")
        zero = next(item for item in self.store.list_profiles() if item["id"] == "zero-policy")
        zero["policy"]["minimum_lead_seconds"] = False
        self.corrupt("profiles", "UPDATE profiles SET data=? WHERE id=?",
                     (json.dumps(zero, sort_keys=True, separators=(",", ":")), "zero-policy"))
        self.assertIn("projection_mismatch:profiles", self.store.verify()["errors"])

    def test_mutated_indexed_column_and_removed_source_link_are_detected(self):
        record = self.ingest()["record"]
        self.corrupt("records", "UPDATE records SET status='needs_review' WHERE id=?", (record["id"],))
        self.assertIn("record_payload_mismatch", self.store.verify()["errors"])
        with sqlite3.connect(self.store.path) as connection:
            connection.execute("DROP TRIGGER record_sources_no_delete")
            connection.execute("DELETE FROM record_sources WHERE record_id=?", (record["id"],))
        self.assertIn("source_link_projection_mismatch", self.store.verify()["errors"])

    def test_unaudited_entity_and_modified_event_are_detected(self):
        with sqlite3.connect(self.store.path) as connection:
            forged = {**self.source, "id": "extra-source"}
            connection.execute("INSERT INTO sources(id,kind,subject,created_at,audit_seq,data) VALUES(?,?,?,?,?,?)",
                               (forged["id"], forged["kind"], forged["subject"], forged["created_at"], 1,
                                json.dumps(forged, sort_keys=True, separators=(",", ":"))))
        self.assertIn("entity_inventory_mismatch:sources", self.store.verify()["errors"])
        self.corrupt("audit_events", "UPDATE audit_events SET hash=? WHERE seq=1", ("f" * 64,))
        self.assertFalse(self.store.verify()["ok"])

    def test_external_checkpoint_detects_consistent_truncation(self):
        record = self.ingest()["record"]
        checkpoint = self.store.verify()
        with sqlite3.connect(self.store.path) as connection:
            for table in ("record_sources", "records", "audit_events"):
                connection.execute(f"DROP TRIGGER {table}_no_delete")
            connection.execute("DELETE FROM record_sources WHERE record_id=?", (record["id"],))
            connection.execute("DELETE FROM records WHERE id=?", (record["id"],))
            connection.execute("DELETE FROM audit_events WHERE seq=?", (checkpoint["count"],))
        self.assertTrue(self.store.verify()["ok"])
        anchored = self.store.verify(expected_count=checkpoint["count"], expected_head=checkpoint["head"])
        self.assertFalse(anchored["ok"])
        self.assertTrue(anchored["external_checkpoint_checked"])
        self.assertIn("external_count_mismatch", anchored["errors"])
        self.assertIn("external_head_mismatch", anchored["errors"])

    def test_corrupt_binary_event_hash_returns_a_safe_json_verification_result(self):
        self.corrupt("audit_events", "UPDATE audit_events SET hash=? WHERE seq=2",
                     (sqlite3.Binary(b"\x00invalid"),))
        result = self.store.verify()
        self.assertFalse(result["ok"])
        self.assertIsNone(result["head"])
        json.dumps(result, allow_nan=False)
        with self.assertRaises(IntegrityError):
            self.ingest()

    def test_export_and_online_backup_are_consistent_and_do_not_overwrite(self):
        record = self.ingest()["record"]
        self.store.review_record(record["id"], "acknowledged", "", "operator")
        exported = self.store.export()
        destination = self.root / "backups" / "snapshot.sqlite3"
        receipt = self.store.backup(destination)
        self.assertEqual(receipt["checkpoint"], exported["checkpoint"])
        self.assertEqual(destination.stat().st_mode & 0o777, 0o600)
        restored = Store(destination)
        self.assertEqual(restored.export(), exported)
        self.ingest(key="later")
        self.assertNotEqual(self.store.verify()["head"], restored.verify()["head"])
        before = hashlib.sha256(destination.read_bytes()).hexdigest()
        with self.assertRaises(ConflictError):
            self.store.backup(destination)
        self.assertEqual(hashlib.sha256(destination.read_bytes()).hexdigest(), before)

    def test_concurrent_identical_requests_create_exactly_one_record(self):
        barrier = threading.Barrier(2)
        def evaluator(*arguments):
            time.sleep(0.05)
            return storage_evaluator(*arguments)
        def submit(_):
            barrier.wait(timeout=5)
            return self.ingest(evaluator=evaluator)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(submit, range(2)))
        self.assertEqual(sorted(item["replayed"] for item in results), [False, True])
        self.assertEqual(len({item["record"]["id"] for item in results}), 1)
        self.assertEqual(self.store.verify()["count"], 3)
        self.assertTrue(self.store.verify()["ok"])

    def test_trusted_history_can_grow_beyond_a_single_request_limit(self):
        for number in range(11):
            self.ingest(key=f"large-{number}", inputs={"reading": number, "annotation": "x" * 100_000})
        final = self.ingest(key="after-large-history")["record"]
        self.assertEqual(final["result"]["metrics"]["previous"], 11)
        self.assertTrue(self.store.verify()["ok"])
        with self.assertRaises(ValidationError):
            self.ingest(key="oversized-request", inputs={"annotation": "x" * 1_000_001})

    def test_real_pending_completion_preserves_forecast_and_original_evidence(self):
        self.add_grid_profile()
        inputs = {"prediction": False, "observation": None,
                  "forecast_window_start": "2026-12-16T11:00:00Z",
                  "forecast_window_end": "2026-12-16T12:00:00Z",
                  "warning_issued_at": "2026-12-16T09:00:00Z",
                  "observed_at": None, "observation_complete": False}
        pending = self.ingest(key="pending", inputs=inputs, app_id="grid.warning_outcome",
                              profile_id="grid-policy", occurred_at=self.now, evaluator=evaluate)["record"]
        self.assertEqual(pending["result"]["status"], "insufficient_evidence")
        self.assertIsNone(self.store.summary()["grid"]["recall"])
        self.now = "2026-12-16T13:00:00Z"
        complete_inputs = {**inputs, "observation": True, "observed_at": "2026-12-16T12:05:00Z",
                           "observation_complete": True}
        with self.assertRaises(ValidationError) as error:
            self.ingest(key="changed-forecast", inputs={**complete_inputs, "prediction": True},
                        app_id="grid.warning_outcome", profile_id="grid-policy", occurred_at=self.now,
                        supersedes=pending["id"], evaluator=evaluate)
        self.assertEqual(error.exception.code, "changed_forecast")
        completed = self.ingest(key="completion", inputs=complete_inputs, app_id="grid.warning_outcome",
                                profile_id="grid-policy", occurred_at=self.now, supersedes=pending["id"],
                                evaluator=evaluate)["record"]
        self.assertEqual(completed["result"]["metrics"]["outcome"], "missed_warning")
        self.assertEqual(completed["result"]["metrics"]["evaluation_mode"], "prospectively_registered")
        original = self.store.get_record(pending["id"])
        self.assertEqual(original["result"], pending["result"])
        self.assertIsNone(original["inputs"]["observation"])
        self.assertEqual(original["superseded_by"], completed["id"])
        with self.assertRaises(ConflictError):
            self.ingest(key="second-completion", inputs=complete_inputs, app_id="grid.warning_outcome",
                        profile_id="grid-policy", occurred_at=self.now, supersedes=pending["id"], evaluator=evaluate)
        summary = self.store.summary()
        self.assertEqual((summary["records"], summary["active_records"], summary["superseded"]), (2, 1, 1))
        self.assertEqual((summary["insufficient_evidence"], summary["needs_review"]), (0, 1))
        self.assertEqual((summary["grid"]["pending"], summary["grid"]["missed_warning"]), (0, 1))
        self.assertEqual(summary["grid"]["recall"], 0.0)
        self.assertIsNone(summary["grid"]["precision"])

    def test_grid_summary_deduplicates_offset_equivalent_windows(self):
        self.add_grid_profile()
        first = {"forecast_window_start": "2026-12-16T11:00:00Z",
                 "forecast_window_end": "2026-12-16T12:00:00Z", "outcome": "missed_warning",
                 "status": "needs_review"}
        self.ingest(key="first-window", inputs=first, app_id="grid.warning_outcome", profile_id="grid-policy")
        replacement = {**first, "forecast_window_start": "2026-12-16T16:30:00+05:30",
                       "forecast_window_end": "2026-12-16T17:30:00+05:30", "outcome": "hit",
                       "status": "accepted"}
        self.ingest(key="same-window", inputs=replacement, app_id="grid.warning_outcome", profile_id="grid-policy")
        grid = self.store.summary()["grid"]
        self.assertEqual((grid["evaluated"], grid["hit"], grid["missed_warning"]), (1, 1, 0))
        self.assertEqual((grid["precision"], grid["recall"]), (1.0, 1.0))
        self.assertEqual(self.store.summary()["records"], 2)

    def test_unrelated_database_and_symlink_are_rejected_without_replacement(self):
        other = self.root / "unrelated.sqlite3"
        with sqlite3.connect(other) as connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
            connection.execute("INSERT INTO unrelated VALUES ('preserve')")
        with self.assertRaises(IntegrityError):
            Store(other)
        with sqlite3.connect(other) as connection:
            self.assertEqual(connection.execute("SELECT value FROM unrelated").fetchone()[0], "preserve")
        link = self.root / "link.sqlite3"
        link.symlink_to(self.store.path)
        with self.assertRaises(StoreError):
            Store(link)


if __name__ == "__main__":
    unittest.main()
