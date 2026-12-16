"""Report regressions over synthetic uploads, never field-performance evidence."""

from copy import deepcopy
from decimal import getcontext, localcontext
import json
import unittest

from .application_reports import ApplicationReportError, MAX_RECORDS, REPORT_VERSION, build_application_report
from .contracts import CONTRACT_VERSION, catalog, evaluate
from .test_contracts import END, ISSUED, NOW, OCCURRED, sample_case, retained


CHECKPOINT = {"count": 30, "head": "a" * 64}


def report_record(app_id="grid.warning_outcome", record_id="record-1", *, inputs=None, policy=None,
                  profile_id="profile-1", subject=None, occurred=OCCURRED, received=NOW, previous=None):
    envelope, profile, context = sample_case(app_id)
    envelope.update(profile_id=profile_id, subject=subject or record_id, occurred_at=occurred)
    envelope["inputs"].update(inputs or {})
    profile["id"] = profile_id
    profile["policy"].update(policy or {})
    for source in context["sources"].values():
        source["subject"] = envelope["subject"]
    context["now"] = received
    if previous:
        envelope["supersedes"] = previous[-1]["id"]
        context["previous_records"] = previous
    result = evaluate(envelope, profile, context)
    return retained(envelope, result, record_id=record_id, received_at=received), profile


def completion_pair(app_id="grid.warning_outcome"):
    origin, profile = report_record(app_id, "pending-1", subject="same-subject", occurred=ISSUED, received=ISSUED,
                                    inputs={"prediction": True, "observation": None, "observed_at": None, "observation_complete": False})
    completion, _ = report_record(app_id, "completed-1", subject="same-subject", previous=[origin],
                                  inputs={"prediction": True, "observation": False})
    return origin, completion, profile


def reviewed(record, decision="resolved"):
    record["review"] = {"id": "review-1", "record_id": record["id"], "decision": decision,
                        "note": "Synthetic review", "actor": "operator", "created_at": NOW}
    return record


class ApplicationReportTests(unittest.TestCase):
    def build(self, records, profiles, app_id=None, **filters):
        app_id = app_id or records[0]["app_id"]
        return build_application_report(app_id, records, profiles, NOW, CHECKPOINT, **filters)

    def assert_invalid(self, records, profiles, *, field=None, code="invalid_application_history", **filters):
        with self.assertRaises(ApplicationReportError) as caught:
            self.build(records, profiles, **filters)
        self.assertEqual(caught.exception.code, code)
        if field is not None:
            self.assertEqual(caught.exception.field, field)
        self.assertNotIn("PRIVATE_SUBMITTED_VALUE", str(caught.exception))

    def test_all_thirty_report_paths_are_json_safe_and_scoped(self):
        for descriptor in catalog():
            with self.subTest(app=descriptor["id"]):
                record, profile = report_record(descriptor["id"])
                original = deepcopy((record, profile, CHECKPOINT))
                report = self.build([record], [profile])
                self.assertEqual(report["report_version"], REPORT_VERSION)
                self.assertEqual(report["application"]["contract_version"], CONTRACT_VERSION)
                self.assertEqual(report["counts"]["current"], 1)
                self.assertEqual(report["counts"][record["result"]["status"]], 1)
                self.assertEqual(report["scope"], "uploaded_records")
                self.assertEqual(report["population_coverage"], "unknown")
                self.assertEqual(report["status_labels"]["accepted"], "within configured rule")
                self.assertEqual(report["checkpoint"], CHECKPOINT)
                json.dumps(report, allow_nan=False)
                self.assertEqual((record, profile, CHECKPOINT), original)

    def test_every_application_reports_absent_inputs_as_insufficient(self):
        for descriptor in catalog():
            with self.subTest(app=descriptor["id"]):
                envelope, profile, context = sample_case(descriptor["id"])
                envelope["inputs"] = {}
                record = retained(envelope, evaluate(envelope, profile, context), received_at=NOW)
                report = self.build([record], [profile])
                self.assertEqual(report["counts"]["insufficient_evidence"], 1)
                self.assertEqual(report["counts"]["pending"], 0)
                self.assertEqual(report["counts"]["other_insufficient"], 1)

    def test_empty_report_does_not_infer_missing_population(self):
        for descriptor in catalog():
            report = self.build([], [], app_id=descriptor["id"])
            self.assertTrue(all(value == 0 for value in report["counts"].values()))
            self.assertEqual(report["groups"], [])
            self.assertEqual(report["population_coverage"], "unknown")

    def test_forecast_errors_sum_exactly_and_keep_a_rational_mean(self):
        records = []
        for index, error in enumerate(("0.1", "0.2", "0.7")):
            record, profile = report_record("finance.stress_forecast_error", "record-" + str(index),
                                            inputs={"forecast_value": "0", "observed_value": error})
            records.append(record)
        before = getcontext().prec
        with localcontext() as arithmetic:
            arithmetic.prec = 2  # The report must not depend on the ambient precision.
            report = self.build(records, [profile])
        self.assertEqual(getcontext().prec, before)
        metric = report["groups"][0]["metrics"]["absolute_error"]
        self.assertEqual(metric, {"unit": "index", "count": 3, "sum": "1", "max": "0.7",
                                  "mean": {"numerator": "1", "denominator": "3"}})

    def test_large_and_tiny_errors_are_aggregated_without_rounding(self):
        first, profile = report_record("water.groundwater_forecast_error", "large",
                                       inputs={"forecast_value": "-1000000000000000000", "observed_value": "1000000000000000000"})
        second, _ = report_record("water.groundwater_forecast_error", "tiny",
                                  inputs={"forecast_value": "0", "observed_value": "0.000000000001"})
        metric = self.build([first, second], [profile])["groups"][0]["metrics"]["absolute_error"]
        self.assertEqual(metric["sum"], "2000000000000000000.000000000001")
        self.assertEqual(metric["mean"], {"numerator": "2000000000000000000000000000001", "denominator": "2000000000000"})

    def test_profiles_policies_and_units_are_never_blended(self):
        records, profiles = [], []
        for key, unit, limit in (("profile-a", "index", "1"), ("profile-b", "index", "10"), ("profile-c", "percent", "1")):
            record, profile = report_record("finance.stress_forecast_error", key, profile_id=key,
                                            inputs={"unit": unit}, policy={"unit": unit, "max_error": limit})
            records.append(record)
            profiles.append(profile)
        report = self.build(records, profiles)
        self.assertEqual([(group["profile_id"], group["unit"]) for group in report["groups"]],
                         [("profile-a", "index"), ("profile-b", "index"), ("profile-c", "percent")])
        self.assertEqual([group["counts"]["needs_review"] for group in report["groups"]], [1, 0, 1])
        selected = self.build(records, {profile["id"]: profile for profile in profiles}, profile_id="profile-b")
        self.assertEqual(selected["counts"]["current"], 1)
        self.assertEqual(selected["groups"][0]["profile_id"], "profile-b")

    def test_binary_outcomes_pending_and_other_insufficient_have_separate_denominators(self):
        for app_id in ("climate.storm_outcome", "grid.warning_outcome", "disaster.flood_warning_outcome"):
            records = []
            for index, (prediction, observation) in enumerate(((True, True), (False, True), (True, False), (False, False))):
                record, profile = report_record(app_id, "binary-" + str(index), inputs={"prediction": prediction, "observation": observation})
                records.append(record)
            pending, _ = report_record(app_id, "pending", inputs={"observation": None, "observed_at": None, "observation_complete": False})
            records.append(pending)
            envelope, _, context = sample_case(app_id)
            envelope.update(subject="missing", inputs={})
            records.append(retained(envelope, evaluate(envelope, profile, context), record_id="missing", received_at=NOW))
            report = self.build(records, [profile])
            metrics = report["groups"][0]["metrics"]
            self.assertEqual(metrics["outcomes"], {"hit": 1, "missed_warning": 1, "false_warning": 1, "correct_quiet": 1})
            self.assertEqual(metrics["evaluated_denominator"], 4)
            self.assertEqual(metrics["pending"], 1)
            self.assertEqual(metrics["other_insufficient"], 1)
            self.assertEqual(metrics["precision"], {"numerator": "1", "denominator": "2", "defined": True})
            self.assertEqual(metrics["recall"], {"numerator": "1", "denominator": "2", "defined": True})
            self.assertEqual(report["counts"]["insufficient_evidence"], 2)

    def test_undefined_binary_ratios_are_explicit_and_zero_is_not_fabricated(self):
        record, profile = report_record(inputs={"observation": None, "observed_at": None, "observation_complete": False})
        metrics = self.build([record], [profile])["groups"][0]["metrics"]
        self.assertEqual(metrics["evaluated_denominator"], 0)
        self.assertEqual(metrics["precision"], {"numerator": "0", "denominator": "0", "defined": False})

    def test_completed_lineage_counts_only_the_current_outcome(self):
        original, completed, profile = completion_pair()
        original["superseded_by"] = completed["id"]
        completed["superseded_by"] = None
        report = self.build([completed, original], [profile])
        self.assertEqual({key: report["counts"][key] for key in ("retained", "current", "superseded", "pending", "needs_review")},
                         {"retained": 2, "current": 1, "superseded": 1, "pending": 0, "needs_review": 1})
        self.assertEqual(report["groups"][0]["metrics"]["outcomes"]["false_warning"], 1)
        self.assertEqual(report["groups"][0]["metrics"]["evaluation_modes"]["prospectively_registered"], 1)

    def test_filter_runs_after_lineage_and_retains_ancestors_of_selected_leaf(self):
        original, completed, profile = completion_pair()
        excluded = self.build([original, completed], [profile], end="2026-12-16T12:00:00Z")
        self.assertEqual(excluded["counts"]["current"], 0)
        self.assertEqual(excluded["counts"]["pending"], 0)
        self.assertEqual(excluded["counts"]["retained"], 0)
        selected = self.build([original, completed], [profile], start=OCCURRED)
        self.assertEqual(selected["counts"]["retained"], 2)
        self.assertEqual(selected["counts"]["current"], 1)
        self.assertEqual(selected["filters"]["time_field"], "current_record.occurred_at")

    def test_utc_filter_start_is_inclusive_and_end_exclusive(self):
        record, profile = report_record("ai.sum_reconciliation")
        self.assertEqual(self.build([record], [profile], start="2026-12-16T18:35:00+05:30")["counts"]["current"], 1)
        report = self.build([record], [profile], end="2026-12-16T18:35:00+05:30")
        self.assertEqual(report["counts"]["current"], 0)
        self.assertEqual(report["filters"]["end"], "2026-12-16T13:05:00.000000Z")

    def test_current_review_is_separate_from_evaluation_and_ancestor_review(self):
        original, completed, profile = completion_pair()
        reviewed(original)
        report = self.build([original, completed], [profile])
        self.assertEqual(report["counts"]["reviewed"], 0)
        self.assertEqual(report["counts"]["unreviewed_needs_review"], 1)
        reviewed(completed)
        report = self.build([original, completed], [profile])
        self.assertEqual(report["counts"]["needs_review"], 1)
        self.assertEqual(report["counts"]["reviewed"], 1)
        self.assertEqual(report["counts"]["unreviewed_needs_review"], 0)
        self.assertEqual(report["groups"][0]["review_counts"]["resolved"], 1)

    def test_arrival_pending_is_separate_from_other_insufficient(self):
        record, profile = report_record("logistics.delivery_delay", inputs={"actual_arrival": None})
        report = self.build([record], [profile])
        self.assertEqual(report["counts"]["pending"], 1)
        self.assertEqual(report["counts"]["insufficient_evidence"], 1)
        self.assertEqual(report["counts"]["other_insufficient"], 0)

    def test_report_does_not_reage_a_historical_binary_outcome(self):
        record, profile = report_record()
        report = build_application_report(record["app_id"], [record], [profile], "2027-12-16T14:00:00Z", CHECKPOINT)
        self.assertEqual(report["counts"]["needs_review"], 1)
        self.assertEqual(report["counts"]["pending"], 0)

    def test_binary_microseconds_do_not_depend_on_ambient_decimal_precision(self):
        record, profile = report_record(inputs={"observed_at": "2026-12-16T13:00:00.123456Z"})
        expected = self.build([record], [profile])
        with localcontext() as arithmetic:
            arithmetic.prec = 2
            actual = self.build([record], [profile])
        self.assertEqual(actual, expected)

    def test_order_determinism_and_no_input_mutation(self):
        original, completed, profile = completion_pair()
        other, _ = report_record(record_id="other-subject")
        inputs = ([original, completed, other], [profile])
        saved = deepcopy(inputs)
        first = self.build(*inputs)
        second = self.build(list(reversed(inputs[0])), {profile["id"]: profile})
        self.assertEqual(first, second)
        self.assertEqual(inputs, saved)

    def test_missing_forked_cyclic_and_incoherent_lineages_fail_closed(self):
        original, completed, profile = completion_pair()
        self.assert_invalid([completed], [profile])
        fork = deepcopy(completed)
        fork["id"] = "fork"
        self.assert_invalid([original, completed, fork], [profile])
        original["superseded_by"] = "wrong-child"
        self.assert_invalid([original, completed], [profile])
        first, delivery_profile = report_record("logistics.delivery_delay", "first", subject="same", inputs={"actual_arrival": None})
        second = deepcopy(first)
        second.update(id="second", supersedes="first")
        first["supersedes"] = "second"
        self.assert_invalid([first, second], [delivery_profile])

    def test_completion_cannot_rewrite_prediction_profile_subject_or_sources(self):
        for change in (lambda value: value["inputs"].update(prediction=False),
                       lambda value: value.update(profile_id="another-profile"),
                       lambda value: value.update(subject="another-subject"),
                       lambda value: value.update(sources=["other-source"])):
            original, completed, profile = completion_pair()
            another_profile = {**deepcopy(profile), "id": "another-profile"}
            change(completed)
            self.assert_invalid([original, completed], [profile, another_profile])

    def test_final_outcome_cannot_be_superseded_or_duplicated(self):
        original, completed, profile = completion_pair()
        extra = deepcopy(completed)
        extra.update(id="extra", supersedes=completed["id"])
        self.assert_invalid([original, completed, extra], [profile])
        extra.pop("supersedes")
        self.assert_invalid([original, completed, extra], [profile])

    def test_malformed_versions_statuses_shapes_and_metrics_fail_closed(self):
        modifications = (
            lambda item: item["result"].update(contract_version="future-version"),
            lambda item: item["result"].update(contract_version=[]),
            lambda item: item["result"].update(status="validated"),
            lambda item: item["result"].update(reason_codes="within_policy"),
            lambda item: item["result"].update(metrics={}),
            lambda item: item["inputs"].update(unrecognized="PRIVATE_SUBMITTED_VALUE"),
            lambda item: item.update(profile_id="missing"),
            lambda item: item.update(result={}),
        )
        for modify in modifications:
            record, profile = report_record("water.groundwater_forecast_error")
            modify(record)
            self.assert_invalid([record], [profile])
        for value in (True, False, -1, "-0.1", "NaN", "Infinity", "1e99999999", 0.5, float("nan"), [], {}, "PRIVATE_SUBMITTED_VALUE"):
            with self.subTest(metric=repr(value)):
                record, profile = report_record("water.groundwater_forecast_error")
                record["result"]["metrics"]["absolute_error"] = value
                self.assert_invalid([record], [profile])

    def test_record_outside_filters_is_still_validated(self):
        record, profile = report_record("water.groundwater_forecast_error")
        record["result"]["contract_version"] = "unrecognized"
        self.assert_invalid([record], [profile], start=NOW)

    def test_binary_outcome_and_metric_corruption_is_rejected(self):
        for modify in (lambda item: item["result"]["metrics"].update(outcome="correct_quiet"),
                       lambda item: item["result"]["metrics"].update(evaluation_mode="prospectively_registered"),
                       lambda item: item["result"]["metrics"].update(lead_seconds=True),
                       lambda item: item["result"]["metrics"].update(observation_age_seconds="-1")):
            record, profile = report_record()
            modify(record)
            self.assert_invalid([record], [profile])

    def test_signed_generic_metrics_and_large_products_remain_valid(self):
        record, profile = report_record("ai.sum_reconciliation", inputs={"reported_total": "-0.3", "terms": ["-0.1", "-0.2"]})
        self.assertEqual(self.build([record], [profile])["counts"]["accepted"], 1)
        record, profile = report_record("research.product_reconciliation", inputs={"reported_product": "1", "factors": ["999999999999999999"] * 64})
        self.assertEqual(self.build([record], [profile])["counts"]["needs_review"], 1)

    def test_invalid_review_cannot_hide_an_unreviewed_result(self):
        for change in (lambda item: item["review"].update(record_id="another-record"),
                       lambda item: item["review"].update(decision="dismissed"),
                       lambda item: item["review"].update(created_at="2027-12-16T14:00:00Z")):
            record, profile = report_record()
            reviewed(record)
            change(record)
            self.assert_invalid([record], [profile])

    def test_bad_dates_profile_filters_and_checkpoint_are_safe_errors(self):
        record, profile = report_record()
        self.assert_invalid([record], [profile], profile_id="absent", code="profile_not_found", field="profile_id")
        self.assert_invalid([record], [profile], start=NOW, end=END, code="invalid_date_range", field="filters")
        self.assert_invalid([record], [profile], start="2026-12-16", code="invalid_timestamp", field="start")
        for checkpoint in ({"count": True, "head": "a" * 64}, {"count": -1, "head": "a" * 64}, {"count": 1, "head": "bad"}):
            with self.assertRaises(ApplicationReportError) as caught:
                build_application_report(record["app_id"], [record], [profile], NOW, checkpoint)
            self.assertEqual(caught.exception.code, "invalid_checkpoint")
        with self.assertRaises(ApplicationReportError) as caught:
            build_application_report("PRIVATE_SUBMITTED_VALUE", [], [], NOW, CHECKPOINT)
        self.assertEqual(caught.exception.code, "unknown_application")
        self.assertNotIn("PRIVATE_SUBMITTED_VALUE", str(caught.exception))

    def test_record_limit_is_checked_before_processing_without_truncation(self):
        with self.assertRaises(ApplicationReportError) as caught:
            build_application_report("grid.warning_outcome", [{}] * (MAX_RECORDS + 1), [], NOW, CHECKPOINT)
        self.assertEqual(caught.exception.code, "application_report_limit")


if __name__ == "__main__":
    unittest.main()
