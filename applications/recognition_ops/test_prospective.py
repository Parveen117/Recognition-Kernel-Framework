"""Exact chronological loop, retained commitments and explicit old-schema upgrades."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from .application_reports import BINARY_APPS, FORECAST_APPS
from .contracts import evaluate
from .prospective import ProspectiveError, validate_history
from .store import (APPLICATION_ID, ConflictError, IntegrityError, Store, StoreError,
                    UnavailableError, ValidationError, _ENTITY_COLUMNS_V2, _SCHEMA_V2,
                    _canonical, _guards)
from .test_contracts import sample_case


START = datetime(2026, 12, 17, 0, 0, tzinfo=timezone.utc)
APP = "water.groundwater_forecast_error"


def stamp(value):
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


class ProspectiveStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.now = START
        self.store = Store(self.directory / "prospective.sqlite3", clock=lambda: stamp(self.now))
        self.profiles = {}
        for app_id in sorted(FORECAST_APPS | BINARY_APPS):
            _, profile, _ = sample_case(app_id)
            profile["id"] = app_id + ".policy"
            self.profiles[app_id] = profile
            self.store.add_profile(profile, "admin")
        for identifier, kind in (("forecast-feed", "forecast"), ("observations", "observation"), ("other-forecast", "forecast")):
            self.store.add_source({"id": identifier, "kind": kind, "reference": "synthetic:" + identifier,
                                   "digest": "a" * 64}, "admin")

    def proposal(self, app_id=APP, **changes):
        proposal = {"profile_id": self.profiles[app_id]["id"], "subject": "synthetic-site",
                    "data_mode": "synthetic", "baseline": "100", "learning_rate": "0.2", "min_history": 0,
                    "forecast_source_id": "forecast-feed", "observation_source_id": "observations"}
        if app_id in FORECAST_APPS:
            proposal.update(model_id="synthetic-model", target_at=stamp(self.now + timedelta(hours=2)))
        else:
            proposal.update(baseline=True, window_start=stamp(self.now + timedelta(hours=1)),
                            window_end=stamp(self.now + timedelta(hours=2)))
        proposal.update(changes)
        return proposal

    def request(self, app_id=APP, proposal=None):
        preview = self.store.prospective_preview(app_id, proposal or self.proposal(app_id))
        return {**preview["proposal"], "expected_count": preview["checkpoint"]["count"],
                "expected_head": preview["checkpoint"]["head"], "expected_state_digest": preview["state_digest"],
                "expected_preview_digest": preview["preview_digest"]}

    def register(self, app_id=APP, proposal=None, key="prediction-1"):
        request = self.request(app_id, proposal)
        return self.store.register_prediction(app_id, request, key, "operator")

    def complete(self, prediction, *, observation="110", key="outcome-1", observed_at=None):
        target = prediction.get("target_at", prediction.get("window_end"))
        self.now = max(self.now, datetime.fromisoformat(target.replace("Z", "+00:00")) + timedelta(minutes=1))
        value = {"observation": observation, "observed_at": observed_at or stamp(self.now), "source_id": "observations"}
        return self.store.complete_prediction(prediction["id"], value, key, "operator")

    def test_all_seven_tasks_register_score_and_train_next_frozen_prediction(self):
        for index, app_id in enumerate(sorted(FORECAST_APPS | BINARY_APPS)):
            with self.subTest(app_id=app_id):
                first = self.register(app_id, key=f"prediction-{index}")["prediction"]
                self.assertEqual(first["status"], "pending")
                self.assertEqual(first["baseline"], first["adaptive"])
                self.assertEqual(first["trained_on_count"], 0)
                observed = "110" if app_id in FORECAST_APPS else False
                outcome = self.complete(first, observation=observed, key=f"outcome-{index}")["outcome"]
                self.assertTrue(outcome["scored"])
                self.now += timedelta(microseconds=1)
                second = self.store.prospective_preview(app_id, self.proposal(app_id))
                self.assertEqual(second["prediction"]["trained_on_count"], 1)
                expected = Decimal("102") if app_id in FORECAST_APPS else Decimal("0.8")
                self.assertEqual(Decimal(second["prediction"]["adaptive"]), expected)
                report = self.store.prospective_report(app_id)
                self.assertEqual(report["counts"]["completed"], 1)
                self.assertEqual(report["groups"][0]["metrics"]["comparison"], "equal")
                self.assertEqual(report["predictions"][0]["adaptive"], first["adaptive"])
                self.assertTrue(self.store.verify()["ok"])
        self.assertEqual(self.store.list_records(), {"items": [], "total": 0})

    def test_preview_is_read_only_and_exact_registration_replays_after_expiry(self):
        checkpoint, original_bytes = self.store.verify(), self.store.path.read_bytes()
        request = self.request()
        self.assertEqual(self.store.verify(), checkpoint)
        self.assertEqual(self.store.path.read_bytes(), original_bytes)
        first = self.store.register_prediction(APP, request, "same-request", "operator")
        self.now += timedelta(days=1)
        self.store.add_source({"id": "later-source", "kind": "report", "reference": "synthetic:later"}, "admin")
        before = self.store.verify()
        retry = self.store.register_prediction(APP, request, "same-request", "operator")
        self.assertTrue(retry["replayed"])
        self.assertEqual(retry["prediction"]["id"], first["prediction"]["id"])
        self.assertEqual(retry["prediction"]["created_at"], first["prediction"]["created_at"])
        self.assertEqual(retry["prediction"]["status"], "overdue")
        self.assertEqual(self.store.verify(), before)
        with self.assertRaises(ConflictError):
            self.store.register_prediction(APP, {**request, "baseline": "101"}, "same-request", "operator")

    def test_received_availability_is_strict_and_delayed_labels_do_not_backdate_learning(self):
        first = self.register()["prediction"]
        self.now += timedelta(days=1)
        result = self.complete(first, observed_at=first["target_at"])
        self.assertLess(result["outcome"]["observed_at"], result["outcome"]["created_at"])
        same_time = self.store.prospective_preview(APP, self.proposal())
        self.assertEqual(same_time["prediction"]["trained_on_count"], 0)
        self.now += timedelta(microseconds=1)
        later = self.store.prospective_preview(APP, self.proposal())
        self.assertEqual(later["prediction"]["trained_on_count"], 1)
        self.assertEqual(later["prediction"]["adaptive"], "102")

    def test_equal_server_availability_forms_one_commutative_update_batch(self):
        first = self.register()["prediction"]
        second = self.register(proposal=self.proposal(target_at=stamp(self.now + timedelta(hours=3))), key="second")["prediction"]
        self.now += timedelta(hours=4)
        self.complete(second, observation="130", key="second-outcome", observed_at=second["target_at"])
        self.complete(first, observation="110", observed_at=first["target_at"])
        self.now += timedelta(microseconds=1)
        preview = self.store.prospective_preview(APP, self.proposal())
        self.assertEqual(preview["prediction"]["trained_on_count"], 2)
        self.assertEqual(preview["state"]["update_batches"], 1)
        self.assertEqual(preview["prediction"]["adaptive"], "104")

    def test_historical_uploads_never_seed_the_prospective_learner(self):
        envelope, _, _ = sample_case(APP)
        proposal = self.proposal()
        envelope.update(profile_id=proposal["profile_id"], subject=proposal["subject"],
                        occurred_at=stamp(self.now), sources=["forecast-feed", "observations"])
        envelope["inputs"].update(forecast_value="100", observed_value="110", model_id=proposal["model_id"],
                                  prediction_issued_at=stamp(self.now - timedelta(hours=2)),
                                  target_at=stamp(self.now - timedelta(hours=1)), observed_at=stamp(self.now))
        self.store.ingest(envelope, "historical-example", "operator", evaluate)
        self.now += timedelta(microseconds=1)
        preview = self.store.prospective_preview(APP, self.proposal())
        self.assertEqual(preview["prediction"]["trained_on_count"], 0)
        self.assertEqual(preview["prediction"]["adaptive"], "100")

    def test_report_preserves_pending_overdue_and_warmup_denominators(self):
        first = self.register(proposal=self.proposal(min_history=5))["prediction"]
        self.complete(first)
        self.now += timedelta(microseconds=1)
        overdue = self.register(proposal=self.proposal(min_history=5), key="will-be-overdue")["prediction"]
        self.now += timedelta(hours=3)
        pending = self.register(proposal=self.proposal(min_history=5), key="still-pending")["prediction"]
        report = self.store.prospective_report(APP)
        self.assertEqual(report["counts"], {"registered": 3, "completed": 1, "pending": 1,
                                           "overdue": 1, "scored": 0, "warmup": 1})
        self.assertEqual(report["groups"][0]["metrics"]["comparison"], "insufficient_data")
        indexed = {item["id"]: item for item in report["predictions"]}
        self.assertEqual(indexed[overdue["id"]]["status"], "overdue")
        self.assertIsNone(indexed[pending["id"]]["outcome"])
        self.assertIsNone(indexed[overdue["id"]]["baseline_loss"])

    def test_mode_config_subject_and_source_channels_are_isolated(self):
        first = self.register()["prediction"]
        self.complete(first)
        self.now += timedelta(microseconds=1)
        for changes in ({"learning_rate": "0.5"}, {"min_history": 5}, {"subject": "second-site"},
                        {"model_id": "second-model"}, {"forecast_source_id": "other-forecast"}):
            with self.subTest(changes=changes):
                candidate = self.store.prospective_preview(APP, self.proposal(**changes))
                self.assertEqual(candidate["prediction"]["trained_on_count"], 0)
        with self.assertRaises(ConflictError) as error:
            self.store.prospective_preview(APP, self.proposal(data_mode="field"))
        self.assertEqual(error.exception.code, "prospective_mode_conflict")
        field = self.store.prospective_preview(APP, self.proposal(subject="separate-field-site", data_mode="field"))
        self.assertEqual(field["prediction"]["trained_on_count"], 0)
        self.assertEqual(self.store.prospective_report(APP, data_mode="field")["counts"]["registered"], 0)

    def test_checkpoint_and_model_binding_prevent_unreviewed_registration(self):
        request = self.request()
        with self.assertRaises(ConflictError) as error:
            self.store.register_prediction(APP, {**request, "learning_rate": "0.5"}, "wrong-model", "operator")
        self.assertEqual(error.exception.code, "prospective_state_changed")
        with self.assertRaises(ConflictError) as error:
            self.store.register_prediction(APP, {**request, "baseline": "101"}, "unreviewed-baseline", "operator")
        self.assertEqual(error.exception.code, "prospective_preview_changed")
        self.store.add_source({"id": "new-source", "kind": "report", "reference": "synthetic:new"}, "admin")
        with self.assertRaises(ConflictError) as error:
            self.store.register_prediction(APP, request, "stale-ledger", "operator")
        self.assertEqual(error.exception.code, "prospective_checkpoint_changed")
        self.assertEqual(self.store.prospective_report(APP)["counts"]["registered"], 0)

    def test_duplicate_target_and_outcome_never_overwrite_or_double_count(self):
        first = self.register()["prediction"]
        with self.assertRaises(ConflictError):
            self.store.prospective_preview(APP, self.proposal(target_at=first["target_at"], learning_rate="0.5"))
        result = self.complete(first)
        payload = {"observation": "110", "observed_at": result["outcome"]["observed_at"], "source_id": "observations"}
        before = self.store.verify()
        self.now += timedelta(days=1)
        retry = self.store.complete_prediction(first["id"], payload, "outcome-1", "operator")
        self.assertTrue(retry["replayed"])
        self.assertEqual(retry["outcome"], result["outcome"])
        self.assertEqual(self.store.verify(), before)
        with self.assertRaises(ConflictError):
            self.store.complete_prediction(first["id"], payload, "different-request", "operator")
        with self.assertRaises(ConflictError):
            self.store.complete_prediction(first["id"], {**payload, "observation": "111"}, "outcome-1", "operator")

    def test_binary_lead_complete_window_staleness_and_boolean_bounds(self):
        app_id = "grid.warning_outcome"
        for changes in ({"window_start": stamp(self.now)}, {"baseline": "true"},
                        {"window_start": stamp(self.now + timedelta(seconds=1))}, {"target_at": stamp(self.now)}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.store.prospective_preview(app_id, self.proposal(app_id, **changes))
        prediction = self.register(app_id)["prediction"]
        with self.assertRaises(ValidationError):
            self.store.complete_prediction(prediction["id"], {"observation": True,
                "observed_at": stamp(self.now), "source_id": "observations"}, "early", "operator")
        self.now += timedelta(days=2)
        with self.assertRaises(ValidationError) as error:
            self.store.complete_prediction(prediction["id"], {"observation": False,
                "observed_at": prediction["window_end"], "source_id": "observations"}, "stale", "operator")
        self.assertEqual(error.exception.code, "prospective_outcome_stale")
        self.assertEqual(self.store.prospective_report(app_id)["counts"]["overdue"], 1)

    def test_future_input_source_and_clock_reversal_fail_without_writes(self):
        invalid = ({"target_at": stamp(self.now)}, {"baseline": 100.0}, {"baseline": True},
                   {"data_mode": []}, {"forecast_source_id": "observations"},
                   {"observation_source_id": "missing"}, {"created_at": stamp(self.now)},
                   {"learning_rate": "nan"}, {"min_history": True})
        checkpoint = self.store.verify()
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(StoreError):
                self.store.prospective_preview(APP, self.proposal(**changes))
        self.assertEqual(self.store.verify(), checkpoint)
        self.now -= timedelta(microseconds=1)
        with self.assertRaises(UnavailableError) as error:
            self.store.prospective_preview(APP, self.proposal())
        self.assertEqual(error.exception.code, "prospective_clock_regressed")

    def test_numeric_nonnegative_domains_and_outcome_channel_remain_bound(self):
        for app_id in ("food_security.crop_forecast_error", "environment.air_quality_error"):
            with self.assertRaises(ValidationError):
                self.store.prospective_preview(app_id, self.proposal(app_id, baseline="-1"))
        prediction = self.register()["prediction"]
        self.now += timedelta(hours=3)
        for change in ({"observation": 110.0}, {"source_id": "forecast-feed"},
                       {"observed_at": stamp(self.now + timedelta(seconds=1))}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                self.store.complete_prediction(prediction["id"], {"observation": "110", "source_id": "observations",
                    "observed_at": stamp(self.now), **change}, "invalid", "operator")

    def test_ordinary_import_cannot_claim_a_reserved_prospective_target(self):
        prediction = self.register()["prediction"]
        self.now += timedelta(hours=3)
        envelope, _, _ = sample_case(APP)
        envelope.update(profile_id=prediction["profile_id"], subject=prediction["subject"],
                        occurred_at=stamp(self.now), sources=["forecast-feed", "observations"])
        envelope["inputs"].update(forecast_value="100", observed_value="110", model_id=prediction["model_id"],
                                  prediction_issued_at=prediction["created_at"], target_at=prediction["target_at"],
                                  observed_at=stamp(self.now))
        with self.assertRaises(ConflictError) as error:
            self.store.ingest(envelope, "ordinary-conflict", "operator", evaluate)
        self.assertEqual(error.exception.code, "prospective_target_reserved")

    def test_existing_future_ordinary_target_cannot_be_registered_twice(self):
        app_id = "grid.warning_outcome"
        proposal = self.proposal(app_id)
        envelope = {"app_id": app_id, "profile_id": proposal["profile_id"], "subject": proposal["subject"],
                    "occurred_at": stamp(self.now), "sources": ["forecast-feed"],
                    "inputs": {"prediction": True, "observation": None, "observation_complete": False,
                               "observed_at": None, "warning_issued_at": stamp(self.now),
                               "forecast_window_start": proposal["window_start"], "forecast_window_end": proposal["window_end"]}}
        self.store.ingest(envelope, "ordinary-pending", "operator", evaluate)
        with self.assertRaises(ConflictError):
            self.store.prospective_preview(app_id, proposal)

    def test_immutable_tables_and_semantic_replay_reject_changed_frozen_predictions(self):
        first = self.register()["prediction"]
        self.complete(first)
        with sqlite3.connect(self.store.path) as connection:
            for table in ("predictions", "prediction_outcomes"):
                for statement in (f"DELETE FROM {table}", f"UPDATE {table} SET created_at='changed'"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        connection.execute(statement)
        exported = self.store.export()
        validate_history(exported["events"])
        changed = deepcopy(exported["events"])
        next(event for event in changed if event["kind"] == "prediction.registered")["entity"]["adaptive"] = "999"
        with self.assertRaises(ProspectiveError):
            validate_history(changed)

    def test_corrupt_projection_disables_reporting_and_future_writes(self):
        self.register()
        with sqlite3.connect(self.store.path) as connection:
            connection.execute("DROP TRIGGER predictions_no_update")
            connection.execute("UPDATE predictions SET data='{}'")
        self.assertFalse(self.store.verify()["ok"])
        with self.assertRaises(IntegrityError):
            self.store.prospective_report(APP)
        with self.assertRaises(IntegrityError):
            self.store.register_prediction(APP, self.request_unchecked(), "after-corruption", "operator")

    def request_unchecked(self):
        return {**self.proposal(), "expected_count": 0, "expected_head": "0" * 64,
                "expected_state_digest": "0" * 64, "expected_preview_digest": "0" * 64}


class ProspectiveMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.path, self.backup = self.directory / "schema2.sqlite3", self.directory / "backup.sqlite3"
        _, profile, _ = sample_case(APP)
        profile.update(created_at=stamp(START), actor="admin")
        with sqlite3.connect(self.path) as connection:
            connection.row_factory = sqlite3.Row
            for statement in _SCHEMA_V2:
                connection.execute(statement)
            _guards(connection, (*_ENTITY_COLUMNS_V2, "record_sources", "audit_events"))
            connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
            connection.execute("PRAGMA user_version=2")
            Store._insert(connection, "profile.created", profile)
        self.old_checkpoint = self.verify_old(self.path)
        self.assertTrue(self.old_checkpoint["ok"])

    @staticmethod
    def verify_old(path):
        with sqlite3.connect(path) as connection:
            connection.row_factory = sqlite3.Row
            return Store._verify(connection, schema_version=2)

    def test_schema_two_migration_preserves_ledger_and_private_verified_backup(self):
        before = self.path.read_bytes()
        with self.assertRaises(IntegrityError) as error:
            Store(self.path)
        self.assertEqual(error.exception.code, "migration_required")
        self.assertEqual(before, self.path.read_bytes())
        receipt = Store.migrate(self.path, self.backup, expected_version=2,
                                expected_count=self.old_checkpoint["count"], expected_head=self.old_checkpoint["head"])
        self.assertEqual((receipt["from_version"], receipt["to_version"]), (2, 3))
        self.assertEqual(receipt["backup"]["schema_version"], 2)
        self.assertTrue(self.verify_old(self.backup)["ok"])
        self.assertEqual(self.backup.stat().st_mode & 0o777, 0o600)
        current = Store(self.path, clock=lambda: stamp(START))
        self.assertEqual(current.verify()["head"], self.old_checkpoint["head"])
        self.assertEqual(current.prospective_report(APP)["counts"]["registered"], 0)

    def test_schema_two_failure_rolls_back_and_keeps_verified_backup(self):
        before = self.path.read_bytes()
        original = Store._upgrade_schema_2
        def interrupt(connection):
            original(connection)
            raise RuntimeError("Synthetic upgrade interruption")
        with patch.object(Store, "_upgrade_schema_2", side_effect=interrupt), self.assertRaises(RuntimeError):
            Store.migrate(self.path, self.backup, expected_version=2)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertTrue(self.verify_old(self.path)["ok"])
        self.assertTrue(self.verify_old(self.backup)["ok"])
        with sqlite3.connect(self.path) as connection:
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='predictions'").fetchone())

    def test_schema_two_bad_checkpoint_is_rejected_before_backup(self):
        before = self.path.read_bytes()
        with self.assertRaises(IntegrityError):
            Store.migrate(self.path, self.backup, expected_version=2,
                          expected_count=self.old_checkpoint["count"] + 1)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.path.read_bytes(), before)

    def test_migration_never_uses_the_source_or_sqlite_auxiliary_paths_for_backup(self):
        before = self.path.read_bytes()
        alias = self.directory / "parent-alias"
        alias.symlink_to(self.directory, target_is_directory=True)
        for suffix in ("", "-journal", "-wal", "-shm"):
            for target in (Path(str(self.path) + suffix), alias / (self.path.name + suffix)):
                with self.subTest(target=target), self.assertRaises(ValidationError) as error:
                    Store.migrate(self.path, target, expected_version=2)
                self.assertEqual(error.exception.code, "invalid_backup_destination")
                self.assertEqual(self.path.read_bytes(), before)
                self.assertTrue(self.verify_old(self.path)["ok"])

    def test_normal_backup_also_rejects_disposable_sqlite_paths(self):
        Store.migrate(self.path, self.backup, expected_version=2)
        current = Store(self.path)
        checkpoint = current.verify()
        for suffix in ("", "-journal", "-wal", "-shm"):
            with self.subTest(suffix=suffix), self.assertRaises(ValidationError):
                current.backup(Path(str(self.path) + suffix))
        self.assertEqual(current.verify(), checkpoint)


if __name__ == "__main__":
    unittest.main()
