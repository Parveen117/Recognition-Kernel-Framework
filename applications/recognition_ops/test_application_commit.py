"""Checkpoint comparisons and evidence writes must share one transaction."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from .contracts import evaluate
from .store import ConflictError, IntegrityError, Store, ValidationError
from .test_contracts import NOW, sample_case


class ApplicationCommitTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.now = "2026-12-16T10:00:00Z"
        self.path = Path(self.temporary.name) / "evidence.sqlite3"
        self.store = Store(self.path, clock=lambda: self.now)
        _, _, context = sample_case()
        for source in context["sources"].values():
            self.store.add_source({key: value for key, value in source.items()
                                   if key not in {"created_at", "actor"}}, "admin")
        self.now = NOW

    def prepare(self, app_id="ai.sum_reconciliation"):
        envelope, profile, _ = sample_case(app_id)
        self.store.add_profile(profile, "admin")
        return [{"request_id": "batch-1", "payload": envelope}]

    def checkpoint(self):
        verified = self.store.verify()
        return {key: verified[key] for key in ("count", "head")}

    def commit(self, items, checkpoint, store=None, evaluator=evaluate):
        return (store or self.store).commit_application_batch(
            items[0]["payload"]["app_id"], items, "operator", evaluator,
            expected_count=checkpoint["count"], expected_head=checkpoint["head"])

    def test_commit_receipt_and_idempotent_recovery_use_exact_checkpoints(self):
        items = self.prepare()
        before = self.checkpoint()
        first = self.commit(items, before)
        self.assertEqual(first["previous_checkpoint"], before)
        self.assertEqual(first["checkpoint"], self.checkpoint())
        self.assertEqual(first["checkpoint"]["count"], before["count"] + 1)
        self.assertEqual(first["evaluated_at"], first["items"][0]["record"]["received_at"])
        self.assertFalse(first["items"][0]["replayed"])
        after = self.checkpoint()
        with self.assertRaises(ConflictError) as caught:
            self.commit(items, before)
        self.assertEqual(caught.exception.code, "checkpoint_changed")
        preview = self.store.preview_application_batch("ai.sum_reconciliation", items, "operator", evaluate)
        recovered = self.commit(items, preview["checkpoint"])
        self.assertTrue(recovered["items"][0]["replayed"])
        self.assertEqual(recovered["checkpoint"], after)
        self.assertEqual(recovered["items"][0]["record"], first["items"][0]["record"])

    def test_intervening_write_rejects_before_evaluation(self):
        items = self.prepare("finance.duplicate_transaction_id")
        preview = self.store.preview_application_batch(items[0]["payload"]["app_id"], items, "operator", evaluate)
        self.store.ingest(items[0]["payload"], "intervening", "operator", evaluate)
        retained = self.store.export()
        def must_not_evaluate(*args):
            self.fail("Stale-checkpoint import reached evaluation")
        with self.assertRaises(ConflictError):
            self.commit(items, preview["checkpoint"], evaluator=must_not_evaluate)
        self.assertEqual(self.store.export(), retained)
        fresh = self.store.preview_application_batch(items[0]["payload"]["app_id"], items, "operator", evaluate)
        self.assertEqual(fresh["summary"]["needs_review"], 1)
        self.assertEqual(self.commit(items, fresh["checkpoint"])["items"][0]["record"]["result"]["status"], "needs_review")

    def test_two_connections_cannot_both_spend_one_reviewed_checkpoint(self):
        items = self.prepare()
        expected = self.checkpoint()
        barrier = threading.Barrier(2)
        def attempt(number):
            store = Store(self.path, clock=lambda: self.now)
            batch = deepcopy(items)
            batch[0]["request_id"] = "concurrent-" + str(number)
            barrier.wait(timeout=10)
            try:
                return self.commit(batch, expected, store=store)
            except ConflictError as error:
                return error.code
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt, range(2)))
        self.assertEqual(sum(isinstance(result, dict) for result in results), 1)
        self.assertEqual(results.count("checkpoint_changed"), 1)
        self.assertEqual(self.checkpoint()["count"], expected["count"] + 1)

    def test_later_invalid_row_rolls_back_entire_guarded_import(self):
        items = self.prepare()
        invalid = deepcopy(items[0])
        invalid["request_id"] = "second"
        invalid["payload"]["sources"] = ["private-unregistered-source"]
        before = self.store.export()
        with self.assertRaises(ValidationError) as caught:
            self.commit(items + [invalid], self.checkpoint())
        self.assertEqual(caught.exception.row, 3)
        self.assertNotIn("private-unregistered-source", str(caught.exception))
        self.assertEqual(self.store.export(), before)

    def test_malformed_or_mismatched_checkpoint_never_appends(self):
        items = self.prepare()
        expected = self.checkpoint()
        before = self.store.export()
        for count, head in ((-1, expected["head"]), (True, expected["head"]),
                            (1.5, expected["head"]), (None, expected["head"]),
                            (expected["count"], None), (expected["count"], "a" * 63),
                            (expected["count"], "A" * 64)):
            with self.subTest(count=count, head=head):
                with self.assertRaises(ValidationError) as caught:
                    self.commit(items, {"count": count, "head": head})
                self.assertEqual(caught.exception.code, "invalid_checkpoint")
        for changed in ({**expected, "count": expected["count"] + 1},
                        {**expected, "head": "0" * 64}):
            with self.assertRaises(ConflictError):
                self.commit(items, changed)
        self.assertEqual(self.store.export(), before)

    def test_guard_does_not_freeze_time_sensitive_decisions(self):
        items = self.prepare("grid.warning_outcome")
        preview = self.store.preview_application_batch("grid.warning_outcome", items, "operator", evaluate)
        self.assertEqual(preview["summary"]["insufficient_evidence"], 0)
        self.now = "2026-12-18T14:00:00Z"
        receipt = self.commit(items, preview["checkpoint"])
        result = receipt["items"][0]["record"]["result"]
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["reason_codes"], ["observation_stale"])
        self.assertEqual(receipt["evaluated_at"], "2026-12-18T14:00:00.000000Z")

    def test_application_identity_and_repeated_ids_fail_before_write(self):
        items = self.prepare()
        expected = self.checkpoint()
        with self.assertRaises(ValidationError) as duplicate:
            self.commit(items + deepcopy(items), expected)
        self.assertEqual(duplicate.exception.code, "duplicate_request_id")
        self.assertEqual(duplicate.exception.row, 3)
        with self.assertRaises(ValidationError) as mismatch:
            self.store.commit_application_batch("grid.warning_outcome", items, "operator", evaluate,
                expected_count=expected["count"], expected_head=expected["head"])
        self.assertEqual(mismatch.exception.code, "application_mismatch")
        self.assertEqual(self.checkpoint(), expected)

    def test_integrity_failure_precedes_checkpoint_comparison(self):
        items = self.prepare()
        expected = self.checkpoint()
        with sqlite3.connect(self.path) as connection:
            connection.execute("DROP TRIGGER sources_no_update")
            connection.execute("UPDATE sources SET data='{}' WHERE id='source-1'")
        with self.assertRaises(IntegrityError) as caught:
            self.commit(items, expected)
        self.assertEqual(caught.exception.code, "ledger_integrity_failed")


if __name__ == "__main__":
    unittest.main()
