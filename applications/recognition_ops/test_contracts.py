"""Direct contract regressions, including all thirty adapters and hostile inputs.

Samples are explicitly synthetic test inputs, not proposed field thresholds.
The reusable sample_case helper supports HTTP/storage integration tests.
"""

from copy import deepcopy
import json
import unittest

from .contracts import CONTRACT_VERSION, ValidationError, catalog, evaluate, validate_policy


NOW = "2026-12-16T14:00:00Z"
OCCURRED = "2026-12-16T13:05:00Z"
START = "2026-12-16T12:00:00Z"
END = "2026-12-16T13:00:00Z"
ISSUED = "2026-12-16T11:50:00Z"
SUBJECT = "asset-1"


def valid_examples():
    """Return fresh synthetic inputs with every required policy field explicit."""
    binary = {"prediction": True, "observation": True,
              "forecast_window_start": START, "forecast_window_end": END,
              "warning_issued_at": ISSUED, "observed_at": END,
              "observation_complete": True}
    binary_policy = {"minimum_lead_seconds": 300, "max_observation_age_seconds": 86400}
    forecast_times = {"prediction_issued_at": ISSUED, "target_at": START, "observed_at": END}
    window = {"window_start": START, "window_end": END}
    measured = {"baseline_at": START, "measured_at": END}
    cases = {}

    def add(app_id, policy, inputs, expected="accepted", sources=None):
        cases[app_id] = {"policy": policy, "inputs": inputs, "expected_status": expected,
                         "sources": sources or ["source-1"]}

    add("climate.storm_outcome", binary_policy, {**binary, "observation": False}, "needs_review")
    add("climate.model_spread", {"max_spread": "0.3", "variable": "temperature", "unit": "degC"},
        {"model_a_value": "1.4", "model_b_value": "1.7", "model_a_id": "model-a", "model_b_id": "model-b",
         "variable": "temperature", "unit": "degC", "target_at": START})
    add("food.cold_chain_excursion", {"max_duration_minutes": "12", "temperature_band_id": "band-1", "unit": "min"},
        {"excursion_minutes": "18", "temperature_band_id": "band-1", "unit": "min", **window}, "needs_review")
    add("food.assay_batch_link", {}, {"evidence_id": "assay-1"}, sources=["assay-1"])
    add("grid.warning_outcome", binary_policy, {**binary, "prediction": False}, "needs_review")
    add("grid.capacity_change", {"max_loss": "10", "max_temperature_difference_c": "2", "protocol_id": "capacity-1", "unit": "Wh"},
        {"baseline_capacity": "100", "measured_capacity": "92", "baseline_protocol_id": "capacity-1",
         "measurement_protocol_id": "capacity-1", "baseline_temperature_c": "25", "measurement_temperature_c": "25",
         "unit": "Wh", **measured})
    add("food_security.crop_forecast_error", {"max_error": "12", "crop": "wheat", "season": "2026", "unit": "t"},
        {"forecast_value": "90", "observed_value": "72", "crop": "wheat", "season": "2026", "model_id": "crop-1",
         "unit": "t", **forecast_times}, "needs_review")
    add("food_security.inventory_balance", {"commodity": "wheat", "unit": "t"},
        {"opening_stock": "50", "incoming_stock": "10", "demand": "54", "commodity": "wheat", "unit": "t", **window})
    add("health.report_evidence_link", {}, {"evidence_id": "source-1"})
    add("health.monitoring_gap", {"max_gap_seconds": 360, "monitor_id": "monitor-1"},
        {"previous_at": "2026-12-16T12:50:00Z", "current_at": "2026-12-16T12:55:00Z", "monitor_id": "monitor-1"})
    add("ai.claim_source_link", {}, {"evidence_id": "source-1"})
    add("ai.sum_reconciliation", {"unit": "count"},
        {"reported_total": "21", "terms": ["9", "13"], "unit": "count", "calculation_id": "calc-1"}, "needs_review")
    add("water.groundwater_forecast_error", {"max_error": "9", "datum": "datum-1", "unit": "cm"},
        {"forecast_value": "210", "observed_value": "217", "datum": "datum-1", "model_id": "groundwater-1",
         "unit": "cm", **forecast_times})
    add("water.paired_lab_difference", {"max_difference": "4", "analyte": "chloride", "method_id": "method-1", "unit": "mg/L"},
        {"reading_a": "48", "reading_b": "36", "analyte": "chloride", "method_a_id": "method-1", "method_b_id": "method-1",
         "unit": "mg/L"}, "needs_review")
    add("security.transcript_binding", {}, {"transcript_digest": "a" * 64, "fixture_id": "fixture-1"}, sources=["fixture-1"])
    add("security.issuer_sequence", {"initial_sequence": 8}, {"sequence": 9}, "needs_review")
    add("finance.duplicate_transaction_id", {}, {"transaction_id": "txn-1"})
    add("finance.stress_forecast_error", {"max_error": "3", "indicator_id": "stress-1", "scale_id": "scale-1", "unit": "index"},
        {"forecast_value": "18", "observed_value": "20", "indicator_id": "stress-1", "scale_id": "scale-1",
         "model_id": "stress-model-1", "unit": "index", **forecast_times})
    add("disaster.flood_warning_outcome", binary_policy, binary)
    add("disaster.slope_displacement", {"max_displacement": "9", "reference_frame": "frame-1", "unit": "mm"},
        {"baseline_position": "10", "current_position": "24", "reference_frame": "frame-1", "unit": "mm", **measured}, "needs_review")
    add("agriculture.soil_sample_link", {}, {"evidence_id": "assay-1"}, sources=["assay-1"])
    add("agriculture.irrigation_excess", {"max_excess": "0", "schedule_id": "schedule-1", "unit": "L"},
        {"actual_volume": "72", "scheduled_volume": "80", "schedule_id": "schedule-1", "unit": "L", **window})
    add("logistics.delivery_delay", {"max_delay_seconds": 1200},
        {"scheduled_arrival": "2026-12-16T12:30:00Z", "actual_arrival": END}, "needs_review")
    add("logistics.custody_sequence", {"initial_sequence": 12}, {"sequence": 12})
    add("research.product_reconciliation", {"unit": "count"},
        {"reported_product": "42", "factors": ["6", "7"], "unit": "count", "calculation_id": "calc-2"})
    add("research.calibration_link", {}, {"evidence_id": "calibration-1"}, sources=["calibration-1"])
    add("quantum.shot_reconciliation", {"circuit_id": "circuit-1"},
        {"reported_total": 100, "counts": [44, 56], "circuit_id": "circuit-1", "run_id": "run-1"})
    add("quantum.error_count_excess", {"max_excess": 0, "protocol_id": "error-1"},
        {"error_count": 7, "reference_count": 3, "exposure_count": 100, "reference_exposure_count": 100,
         "protocol_id": "error-1"}, "needs_review")
    add("environment.air_quality_error", {"max_error": "6", "variable": "PM2.5", "unit": "ug/m3", "averaging_seconds": 3600},
        {"forecast_value": "75", "observed_value": "71", "variable": "PM2.5", "unit": "ug/m3", "averaging_seconds": 3600,
         "model_id": "air-1", **forecast_times})
    add("environment.emissions_balance", {"substance": "CO2", "unit": "kg"},
        {"reported_total": "100", "components": ["70", "34"], "substance": "CO2", "unit": "kg", **window}, "needs_review")
    return deepcopy(cases)


def sample_case(app_id="grid.warning_outcome"):
    """Return (envelope, profile, trusted_context), without sharing mutable state."""
    case = valid_examples()[app_id]
    source_kinds = {"source-1": "report", "assay-1": "assay", "fixture-1": "fixture", "calibration-1": "calibration"}
    sources = {source_id: {"id": source_id, "kind": kind, "reference": "synthetic:" + source_id,
                           "digest": "a" * 64, "subject": SUBJECT,
                           "created_at": "2026-12-16T10:00:00Z", "actor": "test"}
               for source_id, kind in source_kinds.items()}
    envelope = {"app_id": app_id, "profile_id": "profile-1", "subject": SUBJECT,
                "occurred_at": OCCURRED, "sources": case["sources"], "inputs": case["inputs"]}
    profile = {"id": "profile-1", "app_id": app_id, "name": "Synthetic test policy", "policy": case["policy"]}
    context = {"now": NOW, "sources": sources, "previous_records": []}
    return envelope, profile, context


def retained(envelope, result, *, record_id="record-1", received_at=OCCURRED):
    return {**deepcopy(envelope), "id": record_id, "result": deepcopy(result), "received_at": received_at}


class ContractTests(unittest.TestCase):
    def assert_invalid(self, envelope, profile, context, code):
        with self.assertRaises(ValidationError) as caught:
            evaluate(envelope, profile, context)
        self.assertEqual(caught.exception.code, code)
        self.assertIsInstance(caught.exception.field, str)

    def test_all_thirty_have_explicit_contracts_and_valid_examples(self):
        entries = catalog()
        self.assertEqual(len(entries), 30)
        self.assertEqual(len({entry["id"] for entry in entries}), 30)
        self.assertEqual(len({entry["domain"] for entry in entries}), 15)
        self.assertEqual([entry["demo_case"] for entry in entries], list(range(1, 31)))
        self.assertEqual(set(valid_examples()), {entry["id"] for entry in entries})
        for app_id, case in valid_examples().items():
            with self.subTest(app=app_id):
                args = sample_case(app_id)
                before = deepcopy(args)
                result = evaluate(*args)
                self.assertEqual(result["status"], case["expected_status"])
                self.assertEqual(result["contract_version"], CONTRACT_VERSION)
                self.assertEqual(args, before)
                json.dumps(result, allow_nan=False)
                normalized = validate_policy(app_id, case["policy"])
                self.assertEqual(validate_policy(app_id, normalized), normalized)
                json.dumps(normalized, allow_nan=False)

    def test_catalog_returns_independent_objects(self):
        first = catalog()
        first[0]["inputs"][0]["name"] = "changed"
        self.assertEqual(catalog()[0]["inputs"][0]["name"], "prediction")
        self.assertTrue(all(not key.startswith("_") for item in catalog() for key in item))

    def test_no_policy_defaults_or_unknown_policy_fields(self):
        for policy in ({}, {"unit": "count", "unexpected": 1}):
            with self.subTest(policy=policy), self.assertRaises(ValidationError):
                validate_policy("ai.sum_reconciliation", policy)
        self.assertEqual(validate_policy("ai.claim_source_link", {}), {})
        with self.assertRaises(ValidationError):
            validate_policy("unknown.app", {})

    def test_decimal_sum_exact_and_threshold_boundary_inclusive(self):
        envelope, profile, context = sample_case("ai.sum_reconciliation")
        envelope["inputs"].update(reported_total="0.3", terms=["0.1", "0.2"])
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["metrics"]["computed_total"], "0.3")
        envelope["inputs"]["reported_total"] = "0.300000000001"
        self.assertEqual(evaluate(envelope, profile, context)["status"], "needs_review")
        envelope, profile, context = sample_case("climate.model_spread")
        self.assertEqual(evaluate(envelope, profile, context)["status"], "accepted")
        envelope["inputs"]["model_b_value"] = "1.700000000001"
        self.assertEqual(evaluate(envelope, profile, context)["status"], "needs_review")

    def test_decimal_product_does_not_round(self):
        envelope, profile, context = sample_case("research.product_reconciliation")
        envelope["inputs"].update(reported_product="0.02", factors=["0.1", "0.2"])
        self.assertEqual(evaluate(envelope, profile, context)["status"], "accepted")
        envelope["inputs"].update(reported_product="1", factors=["999999999999999999"] * 64)
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["metrics"]["computed_total"], str(999999999999999999 ** 64))

    def test_malformed_and_resource_excessive_numbers_rejected(self):
        for bad in (True, False, "NaN", "Infinity", float("inf"), float("nan"), "1e999999999",
                    "1e-13", "1000000000000000000.000000000001", " 1", "01", [], {}):
            with self.subTest(bad=repr(bad)):
                envelope, profile, context = sample_case("ai.sum_reconciliation")
                envelope["inputs"]["reported_total"] = bad
                with self.assertRaises(ValidationError):
                    evaluate(envelope, profile, context)

    def test_numeric_lists_bounded_and_booleans_are_not_counts(self):
        for terms in ([], ["1"] * 65, [True]):
            envelope, profile, context = sample_case("ai.sum_reconciliation")
            envelope["inputs"]["terms"] = terms
            with self.assertRaises(ValidationError):
                evaluate(envelope, profile, context)
        envelope, profile, context = sample_case("quantum.shot_reconciliation")
        envelope["inputs"]["counts"] = [True, 99]
        self.assert_invalid(envelope, profile, context, "invalid_integer")

    def test_schema_rejects_unknown_fields_missing_envelope_and_profile_mismatch(self):
        envelope, profile, context = sample_case()
        envelope["inputs"]["caller_history"] = []
        self.assert_invalid(envelope, profile, context, "unexpected_field")
        envelope, profile, context = sample_case()
        del envelope["subject"]
        self.assert_invalid(envelope, profile, context, "invalid_envelope")
        envelope, profile, context = sample_case()
        profile["app_id"] = "climate.storm_outcome"
        self.assert_invalid(envelope, profile, context, "profile_mismatch")

    def test_missing_observation_never_becomes_quiet_success(self):
        envelope, profile, context = sample_case()
        envelope["inputs"].update(observation=None, observed_at=None, observation_complete=False)
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["metrics"]["outcome"], "pending")
        envelope["inputs"]["observation_complete"] = True
        self.assertEqual(evaluate(envelope, profile, context)["status"], "insufficient_evidence")
        del envelope["inputs"]["prediction"]
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["reason_codes"], ["inputs_missing"])
        self.assertEqual(result["metrics"]["missing_fields"], ["prediction"])

    def test_binary_four_outcomes_for_each_warning_contract(self):
        for app_id in ("climate.storm_outcome", "grid.warning_outcome", "disaster.flood_warning_outcome"):
            for prediction, observation, outcome, status in (
                (True, True, "hit", "accepted"), (False, True, "missed_warning", "needs_review"),
                (True, False, "false_warning", "needs_review"), (False, False, "correct_quiet", "accepted")):
                with self.subTest(app=app_id, outcome=outcome):
                    envelope, profile, context = sample_case(app_id)
                    envelope["inputs"].update(prediction=prediction, observation=observation)
                    result = evaluate(envelope, profile, context)
                    self.assertEqual(result["status"], status)
                    self.assertEqual(result["metrics"]["outcome"], outcome)
                    self.assertEqual(result["metrics"]["evaluation_mode"], "retrospective")

    def test_future_window_can_be_registered_pending(self):
        envelope, profile, context = sample_case()
        envelope["occurred_at"] = ISSUED
        context["now"] = ISSUED
        envelope["inputs"].update(observation=None, observed_at=None, observation_complete=False)
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["metrics"]["evaluation_mode"], "prospectively_registered")

    def test_binary_time_leakage_and_incomplete_window_rejected(self):
        changes = [({"warning_issued_at": END}, "insufficient_lead"),
                   ({"warning_issued_at": "2026-12-17T11:00:00Z"}, "future_evidence"),
                   ({"forecast_window_end": START}, "invalid_window"),
                   ({"observed_at": "2026-12-16T12:30:00Z"}, "incomplete_window"),
                   ({"observed_at": "2026-12-17T13:00:00Z"}, "future_evidence"),
                   ({"observed_at": "2026-12-16T11:00:00Z"}, "observation_outside_window")]
        for change, code in changes:
            with self.subTest(change=change):
                envelope, profile, context = sample_case()
                envelope["inputs"].update(change)
                self.assert_invalid(envelope, profile, context, code)

    def test_timestamps_need_timezone_and_canonical_windows_deduplicate(self):
        envelope, profile, context = sample_case()
        for timestamp in ("2026-12-16T13:05:00", "2026-12-16", "2026-12-16 13:05:00Z"):
            envelope["occurred_at"] = timestamp
            self.assert_invalid(envelope, profile, context, "invalid_timestamp")
        envelope, profile, context = sample_case()
        envelope["inputs"]["forecast_window_start"] = "2026-12-16T17:30:00+05:30"
        envelope["inputs"]["forecast_window_end"] = "2026-12-16T18:30:00+05:30"
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["metrics"]["forecast_window_start"], START)
        self.assertEqual(result["metrics"]["forecast_window_end"], END)
        envelope["occurred_at"] = "2026-12-17T13:00:00Z"
        self.assert_invalid(envelope, profile, context, "future_record")

    def test_expired_observation_remains_insufficient(self):
        envelope, profile, context = sample_case()
        profile["policy"]["max_observation_age_seconds"] = 3599
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["reason_codes"], ["observation_stale"])

    def pending_record(self):
        pending, profile, context = sample_case()
        pending["occurred_at"] = ISSUED
        pending["inputs"].update(observation=None, observed_at=None, observation_complete=False)
        context["now"] = ISSUED
        record = retained(pending, evaluate(pending, profile, context), received_at=ISSUED)
        complete, _, _ = sample_case()
        complete["supersedes"] = record["id"]
        context["previous_records"] = [record]
        context["now"] = NOW
        return complete, profile, context

    def test_completion_preserves_forecast_and_marks_server_registration(self):
        envelope, profile, context = self.pending_record()
        previous = deepcopy(context["previous_records"][0])
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["metrics"]["evaluation_mode"], "prospectively_registered")
        self.assertEqual(result["metrics"]["outcome"], "missed_warning")
        self.assertEqual(context["previous_records"][0], previous)
        context["previous_records"][0]["received_at"] = OCCURRED
        self.assertEqual(evaluate(envelope, profile, context)["metrics"]["evaluation_mode"], "retrospective")

    def test_completion_rejects_rewritten_forecast_and_removed_source(self):
        envelope, profile, context = self.pending_record()
        envelope["inputs"]["prediction"] = True
        self.assert_invalid(envelope, profile, context, "changed_forecast")
        envelope, profile, context = self.pending_record()
        envelope["sources"] = ["fixture-1"]
        self.assert_invalid(envelope, profile, context, "changed_sources")
        envelope, profile, context = self.pending_record()
        context["previous_records"][0]["profile_id"] = "other-profile"
        self.assert_invalid(envelope, profile, context, "invalid_supersedes")
        envelope, profile, context = self.pending_record()
        context["previous_records"][0]["result"]["status"] = "accepted"
        self.assert_invalid(envelope, profile, context, "invalid_supersedes")
        envelope, profile, context = self.pending_record()
        envelope["supersedes"] = "unknown"
        self.assert_invalid(envelope, profile, context, "invalid_supersedes")

    def test_window_cannot_be_rewritten_or_shadowed_by_an_incomplete_record(self):
        for app_id in ("climate.storm_outcome", "grid.warning_outcome", "disaster.flood_warning_outcome"):
            for incomplete in (False, True):
                with self.subTest(app=app_id, incomplete=incomplete):
                    envelope, profile, context = sample_case(app_id)
                    first = retained(envelope, evaluate(envelope, profile, context))
                    context["previous_records"] = [first]
                    envelope["inputs"]["prediction"] = not envelope["inputs"]["prediction"]
                    envelope["inputs"]["forecast_window_start"] = "2026-12-16T17:30:00+05:30"
                    envelope["inputs"]["forecast_window_end"] = "2026-12-16T18:30:00+05:30"
                    if incomplete:
                        envelope["sources"] = ["unregistered-source"]
                        del envelope["inputs"]["observation"]
                    self.assert_invalid(envelope, profile, context, "duplicate_forecast_window")

    def test_completion_cannot_branch_from_an_already_completed_record(self):
        envelope, profile, context = self.pending_record()
        completed = retained(envelope, evaluate(envelope, profile, context), record_id="completed-1")
        context["previous_records"].append(completed)
        self.assert_invalid(envelope, profile, context, "already_completed")

    def test_future_evidence_is_invalid_even_with_unavailable_sources(self):
        envelope, profile, context = sample_case()
        envelope["sources"] = ["unregistered-source"]
        envelope["inputs"]["observed_at"] = "2026-12-17T13:00:00Z"
        self.assert_invalid(envelope, profile, context, "future_evidence")

    def test_registry_presence_and_subject_are_trusted_context_not_client_lists(self):
        envelope, profile, context = sample_case("food.assay_batch_link")
        context["sources"] = {}
        self.assertEqual(evaluate(envelope, profile, context)["status"], "insufficient_evidence")
        envelope, profile, context = sample_case("food.assay_batch_link")
        context["sources"]["assay-1"]["subject"] = "another-batch"
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["source_subject_mismatch"])
        context["sources"]["assay-1"]["subject"] = None
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["reference_subject_unbound"])
        context["sources"]["assay-1"]["subject"] = SUBJECT
        context["sources"]["assay-1"]["kind"] = "other"
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["reference_kind_mismatch"])
        envelope["inputs"]["evidence_id"] = "source-1"
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["reference_not_declared"])

    def test_source_list_and_future_registry_time_rejected(self):
        envelope, profile, context = sample_case()
        envelope["sources"] *= 2
        self.assert_invalid(envelope, profile, context, "duplicate_source")
        envelope["sources"] = []
        self.assert_invalid(envelope, profile, context, "invalid_sources")
        envelope, profile, context = sample_case()
        context["sources"]["source-1"]["created_at"] = "2026-12-17T10:00:00Z"
        self.assert_invalid(envelope, profile, context, "invalid_context")

    def test_transcript_uses_registered_digest(self):
        envelope, profile, context = sample_case("security.transcript_binding")
        envelope["inputs"]["transcript_digest"] = "b" * 64
        self.assertEqual(evaluate(envelope, profile, context)["status"], "needs_review")
        envelope["inputs"]["transcript_digest"] = "not-a-digest"
        self.assert_invalid(envelope, profile, context, "invalid_digest")
        envelope["inputs"]["transcript_digest"] = "a" * 64
        context["sources"]["fixture-1"]["digest"] = None
        self.assertEqual(evaluate(envelope, profile, context)["status"], "insufficient_evidence")

    def test_sequence_advances_only_accepted_server_history(self):
        for app_id in ("security.issuer_sequence", "logistics.custody_sequence"):
            envelope, profile, context = sample_case(app_id)
            profile["policy"]["initial_sequence"] = 7
            envelope["inputs"]["sequence"] = 7
            first = retained(envelope, evaluate(envelope, profile, context))
            bad = deepcopy(first)
            bad["id"] = "record-bad"
            bad["inputs"]["sequence"] = 99
            bad["result"]["status"] = "needs_review"
            context["previous_records"] = [first, bad]
            envelope["inputs"]["sequence"] = 8
            self.assertEqual(evaluate(envelope, profile, context)["status"], "accepted")
            envelope["inputs"]["sequence"] = 100
            result = evaluate(envelope, profile, context)
            self.assertEqual(result["status"], "needs_review")
            self.assertEqual(result["metrics"]["expected_sequence"], 8)
            envelope["occurred_at"] = START
            self.assert_invalid(envelope, profile, context, "reversed_sequence_time")

    def test_duplicate_detection_uses_same_subject_retained_history(self):
        envelope, profile, context = sample_case("finance.duplicate_transaction_id")
        first = retained(envelope, evaluate(envelope, profile, context))
        context["previous_records"] = [first]
        self.assertEqual(evaluate(envelope, profile, context)["status"], "needs_review")
        context["previous_records"][0]["subject"] = "other-account"
        self.assertEqual(evaluate(envelope, profile, context)["status"], "accepted")
        context["previous_records"][0]["subject"] = SUBJECT
        context["previous_records"][0]["result"]["status"] = "insufficient_evidence"
        self.assertEqual(evaluate(envelope, profile, context)["status"], "accepted")

    def test_policy_unit_variable_reference_and_method_must_match(self):
        for app_id, field, replacement in (
            ("ai.sum_reconciliation", "unit", "kg"),
            ("food_security.crop_forecast_error", "season", "2027"),
            ("water.groundwater_forecast_error", "datum", "other-datum"),
            ("disaster.slope_displacement", "reference_frame", "other-frame"),
            ("environment.air_quality_error", "averaging_seconds", 60),
            ("quantum.shot_reconciliation", "circuit_id", "other-circuit")):
            with self.subTest(app=app_id, field=field):
                envelope, profile, context = sample_case(app_id)
                envelope["inputs"][field] = replacement
                result = evaluate(envelope, profile, context)
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertEqual(result["reason_codes"], ["policy_metadata_mismatch"])
        envelope, profile, context = sample_case("water.paired_lab_difference")
        envelope["inputs"]["method_b_id"] = "different-method"
        self.assertEqual(evaluate(envelope, profile, context)["status"], "insufficient_evidence")

    def test_capacity_comparability_is_required_and_gain_is_not_loss(self):
        envelope, profile, context = sample_case("grid.capacity_change")
        envelope["inputs"]["measurement_temperature_c"] = "28"
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["capacity_temperature_mismatch"])
        envelope["inputs"]["measurement_temperature_c"] = "25"
        envelope["inputs"]["measurement_protocol_id"] = "different-protocol"
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["capacity_protocol_mismatch"])
        envelope["inputs"]["measurement_protocol_id"] = "capacity-1"
        envelope["inputs"]["measured_capacity"] = "101"
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["metrics"]["capacity_loss"], "-1")

    def test_quantum_error_counts_need_equal_exposure(self):
        envelope, profile, context = sample_case("quantum.error_count_excess")
        envelope["inputs"]["reference_exposure_count"] = 200
        self.assertEqual(evaluate(envelope, profile, context)["reason_codes"], ["exposure_mismatch"])
        envelope["inputs"]["error_count"] = 101
        self.assert_invalid(envelope, profile, context, "errors_exceed_exposure")

    def test_early_arrival_is_valid_zero_delay_and_pending_can_complete(self):
        envelope, profile, context = sample_case("logistics.delivery_delay")
        envelope["inputs"]["actual_arrival"] = START
        result = evaluate(envelope, profile, context)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["metrics"]["delay_seconds"], "0")
        envelope["inputs"]["actual_arrival"] = None
        pending = retained(envelope, evaluate(envelope, profile, context))
        self.assertEqual(pending["result"]["status"], "insufficient_evidence")
        context["previous_records"] = [pending]
        envelope["supersedes"] = pending["id"]
        envelope["inputs"]["actual_arrival"] = END
        self.assertEqual(evaluate(envelope, profile, context)["status"], "needs_review")
        envelope["inputs"]["scheduled_arrival"] = END
        self.assert_invalid(envelope, profile, context, "changed_forecast")

    def test_monitoring_reversed_time_rejected(self):
        envelope, profile, context = sample_case("health.monitoring_gap")
        envelope["inputs"]["previous_at"] = END
        self.assert_invalid(envelope, profile, context, "reversed_timestamps")

    def test_numeric_forecast_cannot_use_later_knowledge(self):
        for app_id in ("food_security.crop_forecast_error", "water.groundwater_forecast_error",
                       "finance.stress_forecast_error", "environment.air_quality_error"):
            envelope, profile, context = sample_case(app_id)
            envelope["inputs"]["prediction_issued_at"] = END
            self.assert_invalid(envelope, profile, context, "forecast_time_leakage")

    def test_duration_and_nonnegative_physical_quantities(self):
        envelope, profile, context = sample_case("food.cold_chain_excursion")
        envelope["inputs"]["excursion_minutes"] = "61"
        self.assert_invalid(envelope, profile, context, "duration_exceeds_window")
        envelope, profile, context = sample_case("environment.emissions_balance")
        envelope["inputs"]["components"] = ["5", "-1"]
        self.assert_invalid(envelope, profile, context, "below_minimum")

    def test_validation_errors_do_not_echo_sensitive_values(self):
        envelope, profile, context = sample_case()
        envelope["inputs"]["prediction"] = "private-payload-value"
        with self.assertRaises(ValidationError) as caught:
            evaluate(envelope, profile, context)
        self.assertNotIn("private-payload-value", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
