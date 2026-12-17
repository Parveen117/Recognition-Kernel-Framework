"""Causal ordering and honest comparison controls for the learning adapter.

Every stream in this module is synthetic. Passing these tests establishes
software behavior on the controls, not predictive benefit in the field.
"""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext
import json
import unittest

from .application_reports import ApplicationReportError
from .contracts import evaluate
from .learning import LearningError, build_learning_report, learning_catalog, predict_from_state
from .test_application_reports import report_record
from .test_contracts import retained, sample_case


APP = "water.groundwater_forecast_error"
CHECKPOINT = {"count": 100, "head": "a" * 64}
BASE = datetime(2026, 12, 17, tzinfo=timezone.utc)
NOW = "2026-12-30T00:00:00Z"


def stamp(minutes):
    return (BASE + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def numeric(index, *, issued=None, target=None, observed=None, forecast="100", outcome="110",
            subject="well-1", model_id="model-1", profile_id="profile-1", app_id=APP):
    issued = index * 30 if issued is None else issued
    target = issued + 5 if target is None else target
    observed = target + 5 if observed is None else observed
    return report_record(app_id, "numeric-" + str(index), subject=subject,
                         profile_id=profile_id, occurred=stamp(observed), received=stamp(observed),
                         inputs={"forecast_value": forecast, "observed_value": outcome,
                                 "model_id": model_id, "prediction_issued_at": stamp(issued),
                                 "target_at": stamp(target), "observed_at": stamp(observed)})


def binary(index, *, prediction=False, observation=True, issued=None, target=None,
           observed=None, subject="grid-1", previous=None):
    issued = index * 30 if issued is None else issued
    target = issued + 10 if target is None else target
    observed = target + 10 if observed is None else observed
    pending = observation is None
    occurred = issued if pending else observed
    return report_record("grid.warning_outcome", "binary-" + str(index), subject=subject,
                         occurred=stamp(occurred), received=stamp(occurred), previous=previous,
                         inputs={"prediction": prediction, "observation": observation,
                                 "warning_issued_at": stamp(issued), "forecast_window_start": stamp(target),
                                 "forecast_window_end": stamp(target + 10),
                                 "observed_at": None if pending else stamp(observed),
                                 "observation_complete": not pending})


def report(records, profiles, *, app_id=APP, **kwargs):
    return build_learning_report(app_id, records, profiles, NOW, CHECKPOINT, **kwargs)


class LearningTests(unittest.TestCase):
    def test_catalog_distinguishes_seven_outcome_tasks_from_deterministic_checks(self):
        catalog = learning_catalog()
        self.assertEqual(len(catalog), 30)
        self.assertEqual(sum(item["supported"] for item in catalog), 7)
        self.assertEqual(sum(item["kind"] == "numeric_forecast" for item in catalog), 4)
        self.assertEqual(sum(item["kind"] == "binary_outcome" for item in catalog), 3)
        record, profile = report_record("ai.sum_reconciliation")
        result = report([record], [profile], app_id="ai.sum_reconciliation")
        self.assertFalse(result["eligibility"]["supported"])
        self.assertEqual(result["groups"], [])
        self.assertEqual(result["counts"]["excluded"], 1)
        self.assertFalse(result["auto_promoted"])

    def test_constant_bias_control_has_independently_calculated_predictions(self):
        pairs = [numeric(index) for index in range(3)]
        result = report([pair[0] for pair in pairs], [pairs[0][1]], learning_rate="0.5", min_history=1)
        group = result["groups"][0]
        self.assertEqual([row["adaptive"] for row in group["trajectory"]], ["100", "105", "107.5"])
        self.assertEqual([row["trained_on_count"] for row in group["trajectory"]], [0, 1, 2])
        self.assertEqual((group["counts"]["warmup"], group["counts"]["scored"]), (1, 2))
        self.assertEqual((group["metrics"]["baseline"], group["metrics"]["adaptive"]), ("10", "3.75"))
        self.assertEqual(group["metrics"]["comparison"], "improved")
        self.assertEqual(predict_from_state(group, "100")["adaptive"], "108.75")
        self.assertEqual(group["state"]["updates"], 3)
        self.assertEqual(result["mode"], "historical_replay")
        self.assertEqual(result["field_validation"], "not_established")

    def test_each_supported_application_accepts_its_existing_contract_and_preview_type(self):
        expected = {"climate.storm_outcome", "grid.warning_outcome", "disaster.flood_warning_outcome",
                    "food_security.crop_forecast_error", "water.groundwater_forecast_error",
                    "finance.stress_forecast_error", "environment.air_quality_error"}
        self.assertEqual({entry["id"] for entry in learning_catalog() if entry["supported"]}, expected)
        for app_id in expected:
            with self.subTest(app_id=app_id):
                record, profile = report_record(app_id)
                result = report([record], [profile], app_id=app_id, min_history=0)
                group = result["groups"][0]
                baseline = record["inputs"].get("forecast_value", record["inputs"].get("prediction"))
                preview = predict_from_state(group, baseline)
                self.assertEqual(preview["trained_on_count"], 1)
                self.assertEqual(group["metrics"]["comparison"], "equal")
                self.assertEqual(result["counts"]["updates"], 1)

    def test_delayed_and_equal_time_outcomes_cannot_train_earlier_predictions(self):
        pairs = [numeric(0, issued=0, target=5, observed=100, forecast="0", outcome="10"),
                 numeric(1, issued=10, target=15, observed=20, forecast="0", outcome="20"),
                 numeric(2, issued=20, target=25, observed=30, forecast="0", outcome="30"),
                 numeric(3, issued=21, target=26, observed=31, forecast="0", outcome="40")]
        result = report([pair[0] for pair in pairs], [pairs[0][1]], learning_rate="0.5", min_history=1)
        rows = result["groups"][0]["trajectory"]
        self.assertEqual([row["adaptive"] for row in rows], ["0", "0", "0", "10"])
        self.assertEqual([row["trained_on_count"] for row in rows], [0, 0, 0, 1])
        self.assertEqual(result["counts"]["updates"], 4)

    def test_changing_future_labels_does_not_change_earlier_predictions(self):
        pairs = [numeric(index) for index in range(4)]
        changed, _ = numeric(3, outcome="900")
        first = report([pair[0] for pair in pairs], [pairs[0][1]], learning_rate="0.5", min_history=0)
        second = report([pair[0] for pair in pairs[:3]] + [changed], [pairs[0][1]], learning_rate="0.5", min_history=0)
        keys = ("record_id", "baseline", "adaptive", "trained_on_count", "issued_at")
        projection = lambda result: [{key: row[key] for key in keys} for row in result["groups"][0]["trajectory"]]
        self.assertEqual(projection(first), projection(second))
        self.assertNotEqual(first["groups"][0]["state_digest"], second["groups"][0]["state_digest"])

    def test_simultaneous_outcomes_are_a_commutative_batch(self):
        pairs = [numeric(0, issued=0, target=5, observed=20, forecast="0", outcome="0"),
                 numeric(1, issued=1, target=6, observed=20, forecast="0", outcome="20"),
                 numeric(2, issued=21, target=25, observed=30, forecast="0", outcome="0")]
        records = [pair[0] for pair in pairs]
        result = report(records, [pairs[0][1]], learning_rate="1", min_history=0)
        self.assertEqual(result["groups"][0]["trajectory"][2]["adaptive"], "10")
        self.assertEqual(result["groups"][0]["trajectory"][2]["trained_on_count"], 2)
        self.assertEqual(result["groups"][0]["state"]["update_batches"], 2)
        self.assertEqual(result, report(list(reversed(records)), [pairs[0][1]], learning_rate="1", min_history=0))

    def test_subjects_models_and_policies_do_not_share_learning(self):
        pairs = [numeric(0, subject="a", outcome="140"),
                 numeric(1, subject="a", outcome="140"),
                 numeric(2, subject="b", outcome="140"),
                 numeric(3, subject="a", model_id="model-2", outcome="140"),
                 numeric(4, subject="a", profile_id="policy-2", outcome="140")]
        result = report([pair[0] for pair in pairs], [pairs[0][1], pairs[-1][1]], learning_rate="1", min_history=0)
        self.assertEqual(len(result["groups"]), 4)
        for group in result["groups"]:
            self.assertEqual(group["trajectory"][0]["adaptive"], "100")
        original = next(group for group in result["groups"] if group["subject"] == "a" and group["model_id"] == "model-1" and group["profile_id"] == "profile-1")
        self.assertEqual(original["trajectory"][1]["adaptive"], "140")

    def test_duplicate_target_identity_is_rejected_without_guessing_which_forecast(self):
        first, profile = numeric(0, issued=0, target=10, observed=20)
        second, _ = numeric(1, issued=1, target=10, observed=21)
        with self.assertRaises(LearningError) as caught:
            report([first, second], [profile])
        self.assertEqual(caught.exception.code, "ambiguous_forecast_identity")

    def test_binary_probabilities_use_only_the_same_warning_channel(self):
        pairs = [binary(0), binary(1), binary(2, prediction=True, observation=False)]
        result = report([pair[0] for pair in pairs], [pairs[0][1]], app_id="grid.warning_outcome", learning_rate="0.5", min_history=1)
        group = result["groups"][0]
        self.assertEqual([row["adaptive"] for row in group["trajectory"]], ["0", "0.5", "1"])
        self.assertEqual([row["trained_on_count"] for row in group["trajectory"]], [0, 1, 0])
        self.assertEqual((group["metrics"]["baseline"], group["metrics"]["adaptive"]), ("1", "0.25"))
        self.assertEqual(predict_from_state(group, False)["adaptive"], "0.75")
        self.assertEqual(predict_from_state(group, True)["adaptive"], "0.5")

    def test_pending_completion_is_one_observation_and_keeps_origin(self):
        pending, profile = binary(0, observation=None)
        completed, _ = binary(1, issued=0, target=10, observed=20, previous=[pending])
        later, _ = binary(2, issued=30, target=40, observed=50)
        result = report([completed, later, pending], [profile], app_id="grid.warning_outcome", learning_rate="0.5", min_history=1)
        self.assertEqual(result["counts"]["retained"], 3)
        self.assertEqual(result["counts"]["current"], 2)
        self.assertEqual(result["counts"]["superseded"], 1)
        self.assertEqual(result["counts"]["updates"], 2)
        rows = result["groups"][0]["trajectory"]
        self.assertEqual(rows[0]["origin_record_id"], pending["id"])
        self.assertEqual(rows[1]["adaptive"], "0.5")

    def test_pending_rows_are_neither_negative_labels_nor_scored_outcomes(self):
        pending, profile = binary(0, observation=None)
        later, _ = binary(1, observation=True)
        result = report([pending, later], [profile], app_id="grid.warning_outcome", learning_rate="1", min_history=1)
        group = result["groups"][0]
        self.assertEqual(group["trajectory"][0]["status"], "pending")
        self.assertIsNone(group["trajectory"][0]["observation"])
        self.assertIsNone(group["trajectory"][0]["adaptive_loss"])
        self.assertEqual(group["trajectory"][1]["trained_on_count"], 0)
        self.assertEqual(group["counts"]["pending"], 1)
        self.assertEqual(group["counts"]["updates"], 1)
        self.assertEqual(group["metrics"]["comparison"], "insufficient_data")

    def test_missing_inputs_are_excluded_and_never_train(self):
        envelope, profile, context = sample_case(APP)
        envelope["inputs"] = {}
        missing = retained(envelope, evaluate(envelope, profile, context))
        complete, _ = numeric(1)
        result = report([missing, complete], [profile], min_history=1)
        self.assertEqual(result["counts"]["excluded"], 1)
        self.assertEqual(result["counts"]["updates"], 1)
        self.assertEqual(result["groups"][0]["trajectory"][0]["trained_on_count"], 0)

    def test_adverse_drift_can_be_worse_and_is_not_promoted(self):
        pairs = [numeric(0, outcome="110"), numeric(1, outcome="100"), numeric(2, outcome="100")]
        result = report([pair[0] for pair in pairs], [pairs[0][1]], learning_rate="1", min_history=1)
        metrics = result["groups"][0]["metrics"]
        self.assertEqual((metrics["baseline"], metrics["adaptive"], metrics["difference"]), ("0", "5", "-5"))
        self.assertEqual(metrics["comparison"], "worse")
        self.assertFalse(result["auto_promoted"])

    def test_empty_and_all_pending_histories_have_no_fabricated_score(self):
        empty = report([], [])
        self.assertEqual(empty["groups"], [])
        self.assertEqual(empty["counts"]["evaluated"], 0)
        pending, profile = binary(0, observation=None)
        result = report([pending], [profile], app_id="grid.warning_outcome", min_history=0)
        self.assertIsNone(result["groups"][0]["metrics"]["baseline"])
        self.assertIsNone(result["groups"][0]["metrics"]["adaptive"])

    def test_bounds_are_preserved_by_prediction_preview(self):
        record, profile = numeric(0, forecast="-1000000000000000000", outcome="1000000000000000000")
        group = report([record], [profile], learning_rate="1", min_history=0)["groups"][0]
        self.assertEqual(predict_from_state(group, "1000000000000000000")["adaptive"], "1000000000000000000")
        for value in (True, "NaN", "1e19", "0.0000000000001", 1.25, [], "PRIVATE_VALUE"):
            with self.assertRaises(LearningError) as caught:
                predict_from_state(group, value)
            self.assertEqual(caught.exception.code, "invalid_learning_input")
            self.assertNotIn("PRIVATE_VALUE", str(caught.exception))
        record, profile = numeric(0, app_id="food_security.crop_forecast_error", forecast="100", outcome="0")
        group = report([record], [profile], app_id="food_security.crop_forecast_error", learning_rate="1", min_history=0)["groups"][0]
        self.assertEqual(predict_from_state(group, "1")["adaptive"], "0")
        with self.assertRaises(LearningError):
            predict_from_state(group, "-1")

    def test_state_changes_are_detected_and_binary_inputs_remain_typed(self):
        record, profile = binary(0)
        group = report([record], [profile], app_id="grid.warning_outcome")["groups"][0]
        for value in (0, "0", "false", None):
            with self.assertRaises(LearningError):
                predict_from_state(group, value)
        group["state"]["probabilities"]["false"] = "1"
        with self.assertRaises(LearningError) as caught:
            predict_from_state(group, False)
        self.assertEqual(caught.exception.code, "invalid_learning_state")

    def test_config_rejects_invalid_or_ambiguous_types(self):
        for value in (True, False, "0", "-1", "1.1", "NaN", "1e9999999", 0.2, [], "PRIVATE_VALUE"):
            with self.assertRaises(LearningError) as caught:
                report([], [], learning_rate=value)
            self.assertEqual(caught.exception.code, "invalid_learning_rate")
            self.assertNotIn("PRIVATE_VALUE", str(caught.exception))
        for value in (True, -1, 1001, "5", 1.5):
            with self.assertRaises(LearningError) as caught:
                report([], [], min_history=value)
            self.assertEqual(caught.exception.code, "invalid_min_history")

    def test_whole_history_is_validated_before_profile_filter(self):
        first, profile = numeric(0)
        second, other = numeric(1, profile_id="profile-2")
        second["result"]["metrics"]["absolute_error"] = "999"
        with self.assertRaises(ApplicationReportError):
            report([first, second], [profile, other], profile_id="profile-1")

    def test_failed_lineages_and_future_observations_fail_closed(self):
        pending, profile = binary(0, observation=None)
        completed, _ = binary(1, issued=0, target=10, observed=20, previous=[pending])
        with self.assertRaises(ApplicationReportError):
            report([completed], [profile], app_id="grid.warning_outcome")
        record, profile = numeric(0)
        record["inputs"]["observed_at"] = "2027-01-01T00:00:00Z"
        with self.assertRaises(ApplicationReportError):
            report([record], [profile])

    def test_reproducibility_independent_of_input_order_decimal_context_and_no_mutation(self):
        pairs = [numeric(index, outcome="100.123456789123") for index in range(7)]
        records, profiles = [pair[0] for pair in pairs], [pairs[0][1]]
        saved = deepcopy((records, profiles, CHECKPOINT))
        expected = report(records, profiles, learning_rate="0.123456789123", min_history=2)
        with localcontext() as context:
            context.prec = 2
            actual = report(list(reversed(records)), {profiles[0]["id"]: profiles[0]}, learning_rate="0.123456789123", min_history=2)
        self.assertEqual(actual, expected)
        self.assertEqual((records, profiles, CHECKPOINT), saved)
        json.dumps(actual, allow_nan=False)
        self.assertEqual(expected["counts"]["evaluated"], expected["counts"]["warmup"] + expected["counts"]["scored"])
        self.assertEqual(expected["counts"]["current"], expected["counts"]["eligible"] + expected["counts"]["excluded"])
        self.assertEqual(expected["counts"]["eligible"], expected["counts"]["evaluated"] + expected["counts"]["pending"])

    def test_public_demo_uses_a_verified_temporary_store_and_reports_both_benefit_and_harm(self):
        from .learning_demo import demo_report
        result = demo_report()
        self.assertTrue(result["synthetic"])
        self.assertTrue(result["integrity_verified"])
        self.assertTrue(result["read_only_report_verified"])
        self.assertEqual(result["report"]["counts"]["evaluated"], 42)
        self.assertEqual(result["report"]["counts"]["scored"], 27)
        self.assertEqual([case["comparison"] for case in result["cases"]], ["improved", "equal", "worse"])
        self.assertEqual([case["baseline_mae"] for case in result["cases"]], ["10", "0", "0"])
        self.assertEqual(result["report"]["checkpoint"]["count"], 46)
        self.assertEqual(result["field_validation"], "not_established")


if __name__ == "__main__":
    unittest.main()
