"""Private CLI checks with real temporary ledgers and declared synthetic data."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .__main__ import main
from . import prospective_cli
from .store import Store
from .test_contracts import sample_case


APP = "water.groundwater_forecast_error"


class ProspectiveCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "private-evidence.sqlite3"
        self.now = "2026-12-17T12:00:00Z"
        self.store = Store(self.path, clock=lambda: self.now)
        _, profile, _ = sample_case(APP)
        self.store.add_profile(profile, "admin")
        for identifier, kind in (("forecast-source", "forecast"), ("observation-source", "observation")):
            self.store.add_source({"id": identifier, "kind": kind,
                "reference": "synthetic:" + identifier, "digest": "a" * 64,
                "subject": "private-well"}, "admin")
        self.payload = {
            "profile_id": profile["id"], "subject": "private-well", "model_id": "synthetic-source-model",
            "data_mode": "synthetic", "learning_rate": "0.2", "min_history": 1,
            "baseline": "100.000000000001", "target_at": "2026-12-17T13:00:00Z",
            "forecast_source_id": "forecast-source", "observation_source_id": "observation-source",
        }

    def write_input(self, name, payload):
        path = self.root / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def call(self, command, output, *, db=None, app_id=APP, input_path=None,
             request_id=None, prediction_id=None, **options):
        args = [command, "--db", str(self.path if db is None else db), "--output", str(output)]
        if command == "prospective-outcome":
            args.extend(["--prediction-id", prediction_id])
        else:
            args.extend(["--app-id", app_id])
        if input_path is not None:
            args.extend(["--input", str(input_path)])
        if request_id is not None:
            args.extend(["--request-id", request_id])
        for name, value in options.items():
            args.extend(["--" + name.replace("_", "-"), str(value)])
        stdout, stderr = io.StringIO(), io.StringIO()
        # Only the factory clock is injected. JSON parsing, database preflight,
        # transactions, model selection and private receipt writes remain real.
        with patch("applications.recognition_ops.application_cli.Store", return_value=self.store), \
             redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def preview(self, *, payload=None, name="preview"):
        source = self.write_input(name + "-input.json", self.payload if payload is None else payload)
        output = self.root / (name + ".json")
        before = self.store.verify()
        before_bytes = self.path.read_bytes()
        code, stdout, stderr = self.call("prospective-preview", output, input_path=source)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stderr, "")
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.store.verify(), before)
        self.assertEqual(self.path.read_bytes(), before_bytes)
        self.assertNotIn("private-well", stdout)
        self.assertNotIn(str(self.path), stdout)
        return json.loads(output.read_text())

    def register_input(self, preview, name="register-input.json"):
        return self.write_input(name, {
            **preview["proposal"], "expected_count": preview["checkpoint"]["count"],
            "expected_head": preview["checkpoint"]["head"],
            "expected_state_digest": preview["state_digest"],
            "expected_preview_digest": preview["preview_digest"],
        })

    def test_preview_registration_outcome_learning_and_exact_retry_roundtrip(self):
        preview = self.preview()
        self.assertEqual(preview["prediction"]["baseline"], "100.000000000001")
        source = self.register_input(preview)
        output = self.root / "registered.json"
        code, stdout, stderr = self.call("prospective-register", output, input_path=source,
                                       request_id="synthetic-register-1")
        self.assertEqual(code, 0, stderr)
        self.assertNotIn("private-well", stdout)
        registered = json.loads(output.read_text())
        self.assertFalse(registered["replayed"])
        prediction_id = registered["prediction"]["id"]
        self.assertEqual(registered["prediction"]["baseline"], "100.000000000001")
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)

        self.now = "2026-12-17T14:00:00Z"
        outcome_source = self.write_input("outcome-input.json", {
            "observation": "110.000000000001", "observed_at": "2026-12-17T13:01:00Z",
            "source_id": "observation-source",
        })
        outcome_output = self.root / "outcome.json"
        code, _, stderr = self.call("prospective-outcome", outcome_output,
            prediction_id=prediction_id, input_path=outcome_source, request_id="synthetic-outcome-1")
        self.assertEqual(code, 0, stderr)
        completed = json.loads(outcome_output.read_text())
        self.assertEqual(completed["outcome"]["observation"], "110.000000000001")
        self.assertEqual(outcome_output.stat().st_mode & 0o777, 0o600)
        checkpoint = self.store.verify()

        # Original request guards/time are now stale; exact recovery must still
        # return the retained identity and avoid a duplicate mutation.
        replay_output = self.root / "registered-recovered.json"
        code, _, stderr = self.call("prospective-register", replay_output, input_path=source,
                                   request_id="synthetic-register-1")
        self.assertEqual(code, 0, stderr)
        replay = json.loads(replay_output.read_text())
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["prediction"]["id"], prediction_id)
        code, _, stderr = self.call("prospective-outcome", self.root / "outcome-recovered.json",
            prediction_id=prediction_id, input_path=outcome_source, request_id="synthetic-outcome-1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.store.verify(), checkpoint)

        report_path = self.root / "report.json"
        code, _, stderr = self.call("prospective-report", report_path, data_mode="synthetic")
        self.assertEqual(code, 0, stderr)
        report = json.loads(report_path.read_text())
        self.assertEqual(report["counts"]["registered"], 1)
        self.assertEqual(report["counts"]["completed"], 1)
        self.assertEqual(report["counts"]["pending"], 0)
        self.assertEqual(report_path.stat().st_mode & 0o777, 0o600)

        self.now = "2026-12-17T14:00:01Z"
        next_payload = {**self.payload, "target_at": "2026-12-17T15:00:00Z"}
        next_preview = self.preview(payload=next_payload, name="next-preview")
        self.assertEqual(next_preview["prediction"]["adaptive"], "102.000000000001")
        self.assertEqual(next_preview["prediction"]["trained_on_count"], 1)

    def test_output_reservation_precedes_mutation_and_protects_database(self):
        source = self.register_input(self.preview())
        existing = self.root / "existing.json"
        existing.write_text("private preserved output")
        link = self.root / "receipt-link.json"
        link.symlink_to(existing)
        before = self.store.verify()
        for output in (existing, link, source, self.path,
                       *(Path(str(self.path) + suffix) for suffix in ("-journal", "-wal", "-shm")),
                       self.root / "missing-directory" / "receipt.json"):
            with self.subTest(output=output.name):
                code, stdout, stderr = self.call("prospective-register", output, input_path=source,
                                                request_id="never-register")
                self.assertEqual(code, 2)
                self.assertNotIn("private preserved output", stdout + stderr)
                self.assertNotIn(str(self.root), stdout + stderr)
                self.assertEqual(self.store.verify(), before)
        self.assertEqual(existing.read_text(), "private preserved output")
        self.assertTrue(link.is_symlink())

    def test_receipt_failure_is_recoverable_after_database_commit(self):
        source = self.register_input(self.preview())
        output = self.root / "failed-receipt.json"
        before = self.store.verify()
        with patch("applications.recognition_ops.application_cli._flush_output", side_effect=OSError("private failure")):
            code, stdout, stderr = self.call("prospective-register", output, input_path=source,
                                            request_id="recover-after-failure")
        self.assertEqual(code, 3, stderr)
        self.assertIn("operation is retained", stderr)
        self.assertNotIn("private failure", stderr)
        self.assertFalse(output.exists())
        retained = self.store.verify()
        self.assertEqual(retained["count"], before["count"] + 1)
        recovered_path = self.root / "recovered.json"
        self.now = "2026-12-18T12:00:00Z"
        code, _, stderr = self.call("prospective-register", recovered_path, input_path=source,
                                   request_id="recover-after-failure")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(json.loads(recovered_path.read_text())["replayed"])
        self.assertEqual(self.store.verify(), retained)

    def test_ambiguous_or_unbounded_json_never_mutates_or_echoes_evidence(self):
        before = self.store.verify()
        cases = (
            b'{"private-value":1,"private-value":2}', b'{"nested":{"x":1,"x":2}}',
            b'{"baseline":NaN}', b'{"baseline":Infinity}', b'{"baseline":0.1}',
            b'{"baseline":1e2}', b'[]', b'"private-value"', b'{"private-value":',
            b'\xff', b'{"n":' + b'1' * 101 + b'}',
            b' ' * (prospective_cli.MAX_INPUT_BYTES + 1),
        )
        for index, raw in enumerate(cases):
            source = self.root / f"invalid-{index}.json"
            source.write_bytes(raw)
            output = self.root / f"invalid-receipt-{index}.json"
            with self.subTest(index=index):
                code, stdout, stderr = self.call("prospective-register", output,
                    input_path=source, request_id="invalid-input-request")
                self.assertEqual(code, 2)
                self.assertFalse(output.exists())
                self.assertNotIn("private-value", stdout + stderr)
                self.assertNotIn(str(self.root), stdout + stderr)
                self.assertEqual(self.store.verify(), before)

    def test_input_links_pipes_and_missing_databases_are_rejected(self):
        source = self.write_input("good-input.json", self.payload)
        link = self.root / "input-link.json"
        link.symlink_to(source)
        pipe = self.root / "input-pipe.json"
        os.mkfifo(pipe)
        before = self.store.verify()
        for index, invalid in enumerate((link, pipe, self.root / "missing-input.json")):
            output = self.root / f"bad-source-{index}.json"
            code, stdout, stderr = self.call("prospective-preview", output, input_path=invalid)
            self.assertEqual(code, 2)
            self.assertFalse(output.exists())
            self.assertNotIn(str(invalid), stdout + stderr)
        missing = self.root / "missing.sqlite3"
        empty = self.root / "empty.sqlite3"
        empty.touch()
        for index, invalid in enumerate((missing, empty)):
            output = self.root / f"bad-db-{index}.json"
            code, _, _ = self.call("prospective-preview", output, db=invalid, input_path=source)
            self.assertEqual(code, 2)
            self.assertFalse(output.exists())
        self.assertFalse(missing.exists())
        self.assertEqual(empty.read_bytes(), b"")
        self.assertEqual(self.store.verify(), before)

    def test_mutation_requires_explicit_request_identity(self):
        source = self.register_input(self.preview())
        output = self.root / "no-key.json"
        before = self.store.verify()
        code, stdout, stderr = self.call("prospective-register", output, input_path=source)
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())
        self.assertNotIn(str(source), stdout + stderr)
        self.assertEqual(self.store.verify(), before)

    def test_binary_json_booleans_are_preserved_by_dispatcher(self):
        app_id = "grid.warning_outcome"
        _, profile, _ = sample_case(app_id)
        profile["id"] = "grid-profile"
        self.store.add_profile(profile, "admin")
        payload = {**self.payload, "profile_id": profile["id"], "model_id": None,
                   "baseline": False, "window_start": "2026-12-17T12:10:00Z",
                   "window_end": "2026-12-17T13:00:00Z"}
        del payload["target_at"]
        source = self.write_input("binary-preview-input.json", payload)
        output = self.root / "binary-preview.json"
        code, _, stderr = self.call("prospective-preview", output, app_id=app_id, input_path=source)
        self.assertEqual(code, 0, stderr)
        preview = json.loads(output.read_text())
        self.assertIs(preview["proposal"]["baseline"], False)
        source = self.register_input(preview, "binary-register-input.json")
        output = self.root / "binary-register.json"
        code, _, stderr = self.call("prospective-register", output, app_id=app_id,
            input_path=source, request_id="binary-register")
        self.assertEqual(code, 0, stderr)
        registered = json.loads(output.read_text())
        self.now = "2026-12-17T14:00:00Z"
        source = self.write_input("binary-outcome-input.json", {
            "observation": True, "observed_at": "2026-12-17T13:01:00Z",
            "source_id": "observation-source",
        })
        output = self.root / "binary-outcome.json"
        code, _, stderr = self.call("prospective-outcome", output,
            prediction_id=registered["prediction"]["id"], input_path=source,
            request_id="binary-outcome")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(output.read_text())["outcome"]["observation"], "1")

    def test_migration_dispatch_accepts_explicit_schema_two(self):
        with patch.object(Store, "migrate", return_value={"from_version": 2, "to_version": 3}) as migrate, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = main(["migrate", "--db", str(self.path), "--backup", str(self.root / "migration-backup.sqlite3"),
                         "--expected-version", "2"])
        self.assertEqual(code, 0)
        self.assertEqual(migrate.call_args.kwargs["expected_version"], 2)


if __name__ == "__main__":
    unittest.main()
