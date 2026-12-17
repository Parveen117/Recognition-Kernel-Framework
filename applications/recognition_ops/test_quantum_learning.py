"""Temporal leakage, evidence binding, untrusted backend and actual adapter checks."""

import argparse
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

from .quantum_learning import (
    DATASET_SCHEMA, LEGACY_VIEW, SOURCE_PINS, QuantumLearningError,
    _baseline, _digest, _load_json, run, run_experiment, synthetic_example, validate_dataset,
)


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.data = synthetic_example()

    def reject(self, data):
        with self.assertRaises(QuantumLearningError):
            validate_dataset(data)

    def test_adapter_has_an_explicit_encoding_and_does_not_change_input(self):
        before = copy.deepcopy(self.data)
        data, encoded = validate_dataset(self.data)
        self.assertEqual(self.data, before)
        self.assertIsNot(data, self.data)
        self.assertEqual([r["features"] for r in encoded["holdout"]], [[0, 0], [0, 32], [32, 0], [32, 32]])
        self.assertEqual({r["view"] for rows in encoded.values() for r in rows}, {LEGACY_VIEW})
        data["splits"]["holdout"][0]["outcome"] = 1
        self.assertEqual(self.data, before)

    def test_duplicate_event_id_cannot_cross_or_repeat_within_a_split(self):
        for split in ("initial_train", "later_train", "holdout"):
            with self.subTest(split=split):
                data = copy.deepcopy(self.data)
                data["splits"][split][1]["id"] = data["splits"]["initial_train"][0]["id"]
                self.reject(data)

    def test_correlated_episode_group_cannot_cross_splits(self):
        self.data["splits"]["holdout"][0]["group_id"] = self.data["splits"]["later_train"][0]["group_id"]
        self.reject(self.data)

    def test_late_outcome_cannot_train_a_model_for_an_earlier_prediction(self):
        self.data["splits"]["initial_train"][0]["outcome_available_at"] = "2026-12-11T06:00:00Z"
        self.reject(self.data)

    def test_future_input_and_incomplete_window_are_rejected(self):
        for key, value in (("feature_available_at", "2026-12-12T06:01:00Z"),
                           ("outcome_available_at", "2026-12-12T06:20:00Z"),
                           ("outcome_available_at", "2026-12-15T00:00:00Z")):
            with self.subTest(key=key, value=value):
                data = copy.deepcopy(self.data)
                data["splits"]["holdout"][0][key] = value
                self.reject(data)

    def test_naive_timestamp_is_not_silently_assumed_to_be_utc(self):
        self.data["splits"]["holdout"][0]["predicted_at"] = "2026-12-12T06:00:00"
        self.reject(self.data)

    def test_values_outside_bounds_and_nondecimal_encodings_are_rejected(self):
        for value in ("1.1", "-0.1", "NaN", "Infinity", "1e2", 0.5, True, None):
            with self.subTest(value=value):
                data = copy.deepcopy(self.data)
                data["splits"]["initial_train"][0]["values"][0] = value
                self.reject(data)
        self.data["features"][0]["encoding"] = "guess-from-test-range"
        self.reject(self.data)

    def test_half_turn_endpoints_and_exact_half_even_rounding(self):
        for value, phase in (("0", 0), ("1", 32), ("0.5", 16), ("0.015625", 0), ("0.046875", 2)):
            with self.subTest(value=value):
                data = copy.deepcopy(self.data)
                data["splits"]["initial_train"][0]["values"][0] = value
                _, encoded = validate_dataset(data)
                self.assertEqual(encoded["initial_train"][0]["features"][0], phase)

    def test_boolean_outcome_is_not_a_binary_integer_label(self):
        self.data["splits"]["initial_train"][0]["outcome"] = True
        self.reject(self.data)

    def test_missing_evidence_reference_and_empty_source_digest_are_rejected(self):
        data = copy.deepcopy(self.data)
        data["splits"]["holdout"][0]["outcome_source_id"] = "unregistered"
        self.reject(data)
        self.data["sources"][0]["sha256"] = ""
        self.reject(self.data)

    def test_source_provenance_and_feature_contract_are_bound_to_dataset(self):
        data, encoded = validate_dataset(self.data)
        changed = copy.deepcopy(data)
        changed["sources"][0]["sha256"] = "f" * 64
        changed_data, changed_encoding = validate_dataset(changed)
        self.assertEqual(encoded, changed_encoding)
        self.assertNotEqual(_digest(data), _digest(changed_data))
        changed["features"][0]["provenance"] = "A different declared source map."
        self.assertNotEqual(_digest(changed_data), _digest(validate_dataset(changed)[0]))

    def test_shape_size_eligibility_and_class_controls(self):
        for edit in (
            lambda d: d.update(application_id=[]),
            lambda d: d.update(application_id="ai.sum_reconciliation"),
            lambda d: d.update(unknown=True),
            lambda d: d["splits"].update(holdout=d["splits"]["holdout"][:3]),
            lambda d: d["features"][0].update(upper="0"),
            lambda d: d["features"][1].update(name=d["features"][0]["name"]),
        ):
            data = copy.deepcopy(self.data)
            edit(data)
            self.reject(data)
        for row in self.data["splits"]["holdout"]:
            row["outcome"] = 0
        self.reject(self.data)

    def test_json_duplicate_keys_and_nonfinite_values_are_rejected(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'not-json'):
            with self.assertRaises(QuantumLearningError):
                _load_json(raw)

    def test_classical_comparator_uses_the_same_encoded_inputs_and_training_only(self):
        _, encoded = validate_dataset(self.data)
        report = _baseline(encoded["later_train"], encoded["holdout"])
        self.assertEqual(report["correct"], 4)
        self.assertEqual(report["brier_loss"], "1/9")
        self.assertEqual(report["training_ids"], [r["id"] for r in encoded["later_train"]])
        # A genuinely unseen encoded pair uses a training-derived prior, not a
        # holdout label. Its probability is identical for either test outcome.
        left = [{"id": "new", "features": [10, 20], "target": 0}]
        right = [{"id": "new", "features": [10, 20], "target": 1}]
        p0 = _baseline(encoded["later_train"], left)["predictions"][0]["probability_one"]
        p1 = _baseline(encoded["later_train"], right)["predictions"][0]["probability_one"]
        self.assertEqual((p0, p1), ("1/2", "1/2"))


class UnavailableBackendTests(unittest.TestCase):
    def test_absent_backend_is_unavailable_without_model_results(self):
        with tempfile.TemporaryDirectory() as directory:
            report = run_experiment(Path(directory) / "absent", synthetic_example())
        self.assertEqual(report["status"], "unavailable")
        self.assertNotIn("training", report)
        self.assertNotIn("holdout", report)
        self.assertFalse(report["quantum_advantage_established"])

    def test_mismatched_package_cannot_execute_any_unverified_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "native_relational_qc"
            package.mkdir()
            marker = root / "executed"
            (package / "__init__.py").write_text(f"open({str(marker)!r}, 'w').write('unverified')\n")
            report = run_experiment(root, synthetic_example())
            self.assertFalse(marker.exists())
            self.assertEqual(report["reason_code"], "backend_source_mismatch")

    def test_steps_are_small_integers_and_leakage_is_rejected_before_backend_use(self):
        for steps in (False, 0, 3, 1.0):
            with self.assertRaises(QuantumLearningError):
                run_experiment("/unused", synthetic_example(), steps=steps)
        data = synthetic_example()
        data["splits"]["holdout"][0]["id"] = data["splits"]["initial_train"][0]["id"]
        with self.assertRaises(QuantumLearningError):
            run_experiment("/unused", data)


class PrivateCliTests(unittest.TestCase):
    def test_example_is_private_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "example.json"
            args = argparse.Namespace(command="quantum-learning-example", output=output)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run(args), 0)
                self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
                original = output.read_bytes()
                self.assertEqual(json.loads(original)["schema"], DATASET_SCHEMA)
                self.assertEqual(run(args), 2)
            self.assertEqual(output.read_bytes(), original)

    def test_unavailable_cli_report_is_explicit_and_private(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataset, output = root / "input.json", root / "report.json"
            dataset.write_text(json.dumps(synthetic_example()))
            args = argparse.Namespace(command="quantum-learning-run", dataset=dataset,
                                      backend=root / "missing", output=output, steps=1)
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run(args), 2)
            self.assertEqual(json.loads(output.read_text())["status"], "unavailable")
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            self.assertNotIn("outcome_source_id", stream.getvalue())


@unittest.skipUnless(os.environ.get("RKF_TEST_QUANTUM_BACKEND"), "Optional pinned calculator checkout not supplied")
class ActualCalculatorTests(unittest.TestCase):
    def test_real_fit_warm_start_holdout_and_pins(self):
        data = synthetic_example()
        before = copy.deepcopy(data)
        report = run_experiment(os.environ["RKF_TEST_QUANTUM_BACKEND"], data, steps=1)
        self.assertEqual(report["status"], "completed", report.get("reason_code"))
        self.assertEqual(data, before)
        self.assertEqual(report["dataset_sha256"], _digest(data))
        self.assertEqual(report["holdout_sha256"], _digest(data["splits"]["holdout"]))
        self.assertEqual(len(report["backend"]["source_sha256"]), len(SOURCE_PINS))
        _, encoded = validate_dataset(data)
        train = report["training"]
        self.assertEqual(train["initial"]["model"]["training_sha256"], _digest(encoded["initial_train"]))
        for name in ("cold", "warm"):
            self.assertEqual(train[name]["model"]["training_sha256"], _digest(encoded["later_train"]))
            self.assertEqual(train[name]["training_ids"], [r["id"] for r in encoded["later_train"]])
            self.assertGreater(train[name]["resources"]["circuit_executions"], 0)
            self.assertGreater(train[name]["resources"]["objective_evaluations"], 0)
        self.assertEqual(train["warm"]["trace"][0]["events"][0]["parameters"], train["initial"]["model"]["phase_steps"])
        for name, fitted in (("initial_frozen", train["initial"]), ("cold", train["cold"]), ("warm", train["warm"])):
            self.assertEqual(report["protocol"]["frozen_model_sha256_before_holdout"][name], _digest(fitted["model"]))
            self.assertEqual(report["holdout"][name]["examples"], 4)
        self.assertEqual(report["classical_baselines"]["later_only"]["correct"], 4)
        self.assertEqual(report["hardware_jobs"], 0)
        self.assertFalse(report["learning_speedup_established"])
        self.assertFalse(report["quantum_advantage_established"])


if __name__ == "__main__":
    unittest.main()
