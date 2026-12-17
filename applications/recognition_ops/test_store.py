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
from unittest.mock import patch

from .contracts import evaluate
from .store import ConflictError, IntegrityError, NotFoundError, Store, StoreError, ValidationError
from .test_pilots import AFTER, BEFORE, grid_record, pilot_plan, pilot_references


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


class PilotStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.now = BEFORE
        self.store = Store(self.root / "current.sqlite3", clock=lambda: self.now)
        profile, sources = pilot_references()
        profile["policy"]["max_observation_age_seconds"] = 86400
        self.store.add_profile(profile, "admin")
        for source in sources.values():
            self.store.add_source({key: source[key] for key in ("id", "kind", "reference", "digest", "subject")}, "admin")
        self.plan = self.store.add_pilot(pilot_plan(), "admin")
        self.now = AFTER

    @staticmethod
    def payload(**changes):
        record = grid_record(**changes)
        return {key: record[key] for key in ("app_id", "profile_id", "subject", "occurred_at", "sources", "inputs")}

    def batch(self, items):
        return self.store.ingest_pilot_batch(self.plan["id"], items, "operator", evaluate)

    def test_pilot_is_durable_immutable_audited_and_source_bound(self):
        self.assertEqual(Store(self.store.path).get_pilot(self.plan["id"]), self.plan)
        self.assertEqual(self.store.list_pilots(), [self.plan])
        self.assertEqual(self.store.export()["pilots"], [self.plan])
        self.assertEqual(self.store.export()["events"][-1]["kind"], "pilot.created")
        with self.assertRaises(ConflictError):
            self.store.add_pilot(pilot_plan(name="Replacement"), "admin")
        with self.assertRaises(StoreError):
            self.store.add_pilot(pilot_plan(id="other"), "operator")
        with sqlite3.connect(self.store.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 3)
            for statement in ("UPDATE pilots SET plan_digest='changed'", "DELETE FROM pilots"):
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute(statement)
        with self.assertRaises(ValidationError):
            self.store.add_pilot(pilot_plan(id="bad-source", forecast_source_id="other-source"), "admin")

    def test_pilot_batches_are_atomic_and_replays_preserve_checkpoint(self):
        before = self.store.verify()
        first = {"request_id": "first", "payload": self.payload()}
        invalid = {"request_id": "outside", "payload": self.payload(subject="outside-asset")}
        with self.assertRaises(ValidationError):
            self.batch([first, invalid])
        self.assertEqual(self.store.verify(), before)
        valid = self.batch([first])[0]
        checkpoint = self.store.verify()
        replayed = self.batch([first])[0]
        self.assertEqual(replayed["record"]["id"], valid["record"]["id"])
        self.assertTrue(replayed["replayed"])
        self.assertEqual(self.store.verify(), checkpoint)
        report = self.store.pilot_report(self.plan["id"])
        self.assertEqual((report["counts"]["evaluated"], report["counts"]["missing"]), (1, 3))
        self.assertEqual(report["checkpoint"], {"count": checkpoint["count"], "head": checkpoint["head"]})

    def test_ordinary_idempotent_record_with_missing_pilot_source_is_rejected_by_pilot_gate(self):
        payload = self.payload()
        payload["sources"] = ["forecast-feed"]
        self.store.ingest(payload, "ordinary", "operator", evaluate)
        checkpoint = self.store.verify()
        with self.assertRaises(ValidationError) as error:
            self.batch([{"request_id": "ordinary", "payload": payload}])
        self.assertEqual(error.exception.code, "pilot_observation_source_missing")
        self.assertEqual(self.store.verify(), checkpoint)
        report = self.store.pilot_report(self.plan["id"])
        self.assertEqual((report["counts"]["source_mismatch"], report["counts"]["evaluated"]), (1, 0))

    def test_corrupted_plan_blocks_reports_lists_and_new_writes(self):
        changed = {**self.plan, "subjects": ["asset-1"]}
        with sqlite3.connect(self.store.path) as connection:
            connection.execute("DROP TRIGGER pilots_no_update")
            connection.execute("UPDATE pilots SET data=? WHERE id=?",
                               (json.dumps(changed, sort_keys=True, separators=(",", ":")), self.plan["id"]))
        verification = self.store.verify()
        self.assertFalse(verification["ok"])
        self.assertIn("pilot_contract_mismatch", verification["errors"])
        for operation in (lambda: self.store.pilot_report(self.plan["id"]), self.store.list_pilots,
                          lambda: self.store.get_pilot(self.plan["id"]),
                          lambda: self.batch([{"request_id": "new", "payload": self.payload()}])):
            with self.assertRaises(IntegrityError):
                operation()

    def test_external_checkpoint_detects_consistent_truncation_while_population_stays_fixed(self):
        record = self.batch([{"request_id": "last", "payload": self.payload()}])[0]["record"]
        checkpoint = self.store.verify()
        with sqlite3.connect(self.store.path) as connection:
            for table in ("record_sources", "records", "audit_events"):
                connection.execute(f"DROP TRIGGER {table}_no_delete")
            connection.execute("DELETE FROM record_sources WHERE record_id=?", (record["id"],))
            connection.execute("DELETE FROM records WHERE id=?", (record["id"],))
            connection.execute("DELETE FROM audit_events WHERE seq=?", (checkpoint["count"],))
        report = self.store.pilot_report(self.plan["id"])
        self.assertEqual((report["counts"]["planned"], report["counts"]["missing"]), (4, 4))
        with self.assertRaises(IntegrityError):
            self.store.pilot_report(self.plan["id"], expected_count=checkpoint["count"], expected_head=checkpoint["head"])

    def test_report_and_checkpoint_use_one_snapshot_during_concurrent_ingestion(self):
        self.batch([{"request_id": "first", "payload": self.payload()}])
        checkpoint = self.store.verify()
        writer = Store(self.store.path, clock=lambda: AFTER)
        entered_evaluator = threading.Event()
        future = None

        def evaluator(*args):
            entered_evaluator.set()
            return evaluate(*args)

        with ThreadPoolExecutor(max_workers=1) as executor:
            def report_clock():
                nonlocal future
                future = executor.submit(writer.ingest, self.payload(subject="asset-2"), "concurrent", "operator", evaluator)
                self.assertTrue(entered_evaluator.wait(3), "Concurrent writer did not reach its transaction")
                return AFTER

            self.store.clock = report_clock
            report = self.store.pilot_report(self.plan["id"])
            self.store.clock = lambda: AFTER
            future.result(timeout=3)
        self.assertEqual(report["counts"]["evaluated"], 1)
        self.assertEqual(report["checkpoint"], {"count": checkpoint["count"], "head": checkpoint["head"]})
        self.assertEqual(self.store.pilot_report(self.plan["id"])["counts"]["evaluated"], 2)
        self.assertNotEqual(self.store.verify()["head"], report["checkpoint"]["head"])


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path = self.root / "schema1.sqlite3"
        self.backup = self.root / "private-backup" / "schema1.sqlite3"
        self.create_schema1()

    def create_schema1(self):
        # The predecessor table statements are retained independently of the
        # additive pilot DDL. Populate actual immutable, hash-linked v1 rows.
        from .store import APPLICATION_ID, _ENTITY_COLUMNS_V1, _SCHEMA_V1, _canonical, _guards
        profile, sources = pilot_references()
        profile = {**profile, "actor": "admin", "created_at": BEFORE}
        record = grid_record()
        envelope = Store._envelope({key: record[key] for key in ("app_id", "profile_id", "subject", "occurred_at", "sources", "inputs")})
        record.update(envelope)
        record.update(request_id="old-request", payload_digest=hashlib.sha256(_canonical(envelope).encode()).hexdigest())
        with sqlite3.connect(self.path) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            for statement in _SCHEMA_V1:
                connection.execute(statement)
            _guards(connection, (*_ENTITY_COLUMNS_V1, "record_sources", "audit_events"))
            connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
            connection.execute("PRAGMA user_version=1")
            Store._insert(connection, "profile.created", profile)
            for source in sources.values():
                Store._insert(connection, "source.created", source)
            Store._insert(connection, "record.ingested", record)
        self.old_rows = self.rows(self.path)
        self.old_checkpoint = self.verify_v1(self.path)
        self.assertTrue(self.old_checkpoint["ok"])

    @staticmethod
    def rows(path):
        from .store import _ENTITY_COLUMNS_V1
        with sqlite3.connect(path) as connection:
            return {table: connection.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
                    for table in (*_ENTITY_COLUMNS_V1, "record_sources", "audit_events")}

    @staticmethod
    def verify_v1(path):
        with sqlite3.connect(path) as connection:
            connection.row_factory = sqlite3.Row
            return Store._verify(connection, schema_version=1)

    def test_old_database_requires_explicit_migration_and_preserves_every_old_row(self):
        original_bytes = self.path.read_bytes()
        with self.assertRaises(IntegrityError) as error:
            Store(self.path)
        self.assertEqual(error.exception.code, "migration_required")
        self.assertEqual(self.path.read_bytes(), original_bytes)
        receipt = Store.migrate(self.path, self.backup, expected_version=1,
                                expected_count=self.old_checkpoint["count"], expected_head=self.old_checkpoint["head"])
        self.assertEqual((receipt["from_version"], receipt["to_version"]), (1, 3))
        self.assertEqual(receipt["checkpoint"], {"count": self.old_checkpoint["count"], "head": self.old_checkpoint["head"]})
        self.assertEqual(self.rows(self.path), self.old_rows)
        self.assertEqual(self.rows(self.backup), self.old_rows)
        self.assertTrue(self.verify_v1(self.backup)["ok"])
        self.assertEqual(self.backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.backup.parent.stat().st_mode & 0o777, 0o700)
        upgraded = Store(self.path, clock=lambda: AFTER)
        self.assertTrue(upgraded.verify()["ok"])
        self.assertEqual(upgraded.list_pilots(), [])
        self.assertEqual(upgraded.verify()["head"], self.old_checkpoint["head"])
        upgraded.add_pilot(pilot_plan(), "admin")
        self.assertEqual(upgraded.pilot_report("grid-pilot")["counts"]["evaluated"], 1)
        with self.assertRaises(IntegrityError):
            Store.migrate(self.path, self.root / "second-backup.sqlite3")

    def test_upgrade_failure_rolls_back_schema_and_retains_verified_backup(self):
        original_bytes = self.path.read_bytes()
        original_upgrade = Store._upgrade_schema_1

        def failing_upgrade(connection):
            original_upgrade(connection)
            raise RuntimeError("Injected interruption after additive DDL")

        with patch.object(Store, "_upgrade_schema_1", side_effect=failing_upgrade):
            with self.assertRaises(RuntimeError):
                Store.migrate(self.path, self.backup)
        self.assertEqual(self.path.read_bytes(), original_bytes)
        self.assertEqual(self.rows(self.path), self.old_rows)
        self.assertEqual(self.rows(self.backup), self.old_rows)
        self.assertTrue(self.verify_v1(self.path)["ok"])
        self.assertTrue(self.verify_v1(self.backup)["ok"])
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='pilots'").fetchone())

    def test_bad_checkpoint_and_existing_backup_never_migrate_or_overwrite(self):
        original_bytes = self.path.read_bytes()
        with self.assertRaises(IntegrityError):
            Store.migrate(self.path, self.backup, expected_count=self.old_checkpoint["count"] + 1)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.path.read_bytes(), original_bytes)
        self.backup.parent.mkdir()
        self.backup.write_bytes(b"preserve-existing-backup")
        with self.assertRaises(ConflictError):
            Store.migrate(self.path, self.backup)
        self.assertEqual(self.backup.read_bytes(), b"preserve-existing-backup")
        self.assertEqual(self.path.read_bytes(), original_bytes)
        with self.assertRaises(ValidationError):
            Store.migrate(self.path, self.root / "invalid.sqlite3", expected_version=True)

    def test_corrupt_legacy_projection_is_rejected_before_backup_or_ddl(self):
        with sqlite3.connect(self.path) as connection:
            connection.execute("DROP TRIGGER profiles_no_update")
            connection.execute("UPDATE profiles SET app_id='changed'")
        corrupted_bytes = self.path.read_bytes()
        with self.assertRaises(IntegrityError):
            Store.migrate(self.path, self.backup)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.path.read_bytes(), corrupted_bytes)


if __name__ == "__main__":
    unittest.main()
