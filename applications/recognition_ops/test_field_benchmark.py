"""Finite controls for independent, complete-cohort matched scoring."""
from copy import deepcopy
import unittest

from .field_benchmark import VERSION, digest, evaluate, metric, rational
from .contracts import catalog
from fractions import Fraction

FROZEN = "2026-12-01T00:00:00+00:00"
BEFORE = "2026-12-01T01:00:00+00:00"
TARGET = "2026-12-02T00:00:00+00:00"
AUDIT = "2026-12-02T01:00:00+00:00"
LABEL = "2026-12-03T00:00:00+00:00"
NOW = "2026-12-04T00:00:00+00:00"


def fixture(app):
    kind = metric(app)
    plan = dict(version=VERSION, app_id=app, data_mode="synthetic",
                unit={"food_security.crop_forecast_error": "t",
                      "water.groundwater_forecast_error": "cm",
                      "finance.stress_forecast_error": "index",
                      "environment.air_quality_error": "ug_m3"}.get(app, "1"),
                frozen_at=FROZEN, candidate_id="candidate", baseline_id="baseline",
                observation_id="independent-label", protocol_sha256="a"*64,
                targets=[dict(id=k, target_at=TARGET) for k in ("a", "b")])
    if kind == "mae":
        values = (("10", "20"), ("12", "24"), ("10", "20"))
    elif kind == "brier":
        values = (("0.75", "0.25"), ("0.25", "0.75"), (True, False))
    else:
        values = ((True, False), (False, True), (True, False))
    when = AUDIT if kind == "decision_error_rate" else BEFORE
    rows = [[dict(target_id=k, source_id=source, evidence_sha256="b"*64,
                  available_at=date, value=v) for k, v in zip(("a", "b"), pair)]
            for source, pair, date in zip(("candidate", "baseline", "independent-label"),
                                           values, (when, when, LABEL))]
    return plan, *rows


def score(plan, c, b, o, **kw):
    return evaluate(plan, kw.get("pin", digest(plan)), c, b, o, kw.get("now", NOW))


class FieldBenchmarkTest(unittest.TestCase):
    def test_all_thirty_contracts(self):
        apps = catalog()
        self.assertEqual(len(apps), 30)
        counts = {"mae": 0, "brier": 0, "decision_error_rate": 0}
        for app in apps:
            with self.subTest(app=app["id"]):
                plan, c, b, o = fixture(app["id"])
                report = score(plan, c, b, o)
                counts[report["metric"]] += 1
                losses = {"mae": (0, 3), "brier": (Fraction(1, 16), Fraction(9, 16)),
                          "decision_error_rate": (0, 1)}[report["metric"]]
                for key, value in zip(("candidate_loss", "baseline_loss"), losses):
                    self.assertEqual(report[key], rational(Fraction(value)))
                self.assertEqual(report["counts"]["paired"], 2)
                self.assertTrue(report["complete_cohort"])
                self.assertEqual(report["comparison"], "candidate_lower_observed_loss")
                self.assertEqual(report["field_validation"], "not_established")
        self.assertEqual(counts, {"mae": 4, "brier": 3, "decision_error_rate": 23})

    def test_missing_denominators(self):
        plan, c, b, o = fixture("grid.warning_outcome")
        report = score(plan, c[:1], b, o[:1])
        self.assertEqual(report["counts"]["planned"], 2)
        self.assertEqual(report["counts"]["missing_candidate"], 1)
        self.assertEqual(report["counts"]["missing_observation"], 1)
        self.assertEqual(report["due_pair_coverage"], rational(Fraction(1, 2)))
        self.assertEqual(report["comparison"], "incomplete_cohort")
        empty = score(plan, [], [], [])
        self.assertIsNone(empty["candidate_loss"])
        self.assertEqual(empty["counts"]["missing_observation"], 2)

    def test_future_population(self):
        plan, c, b, o = fixture("grid.warning_outcome")
        plan["targets"][1]["target_at"] = "2026-12-05T00:00:00+00:00"
        report = score(plan, c, b, o[:1])
        self.assertEqual(report["counts"]["future"], 1)
        self.assertFalse(report["complete_cohort"])

    def test_tie_and_baseline_win(self):
        plan, c, b, o = fixture("water.groundwater_forecast_error")
        for i in range(2):
            c[i]["value"] = b[i]["value"]
        self.assertEqual(score(plan, c, b, o)["comparison"], "equal_observed_loss")
        c[0]["value"] = "100"
        self.assertEqual(score(plan, c, b, o)["comparison"], "baseline_lower_observed_loss")

    def test_late_forecast_rejected(self):
        plan, c, b, o = fixture("grid.warning_outcome")
        c[0]["available_at"] = TARGET
        with self.assertRaises(ValueError):
            score(plan, c, b, o)

    def test_audit_and_label_tie_not_scored(self):
        plan, c, b, o = fixture("ai.claim_source_link")
        c[0]["available_at"] = LABEL
        result = score(plan, c, b, o)
        self.assertEqual(result["counts"]["chronology_conflict"], 1)
        self.assertEqual(result["comparison"], "incomplete_cohort")

    def test_reject_mutated_plan(self):
        plan, c, b, o = fixture("grid.warning_outcome")
        pin = digest(plan)
        plan["targets"].pop()
        with self.assertRaises(ValueError):
            score(plan, c[:1], b[:1], o[:1], pin=pin)

    def test_reject_invalid_records(self):
        plan, c, b, o = fixture("grid.warning_outcome")
        for name, value in (("target_id", "unknown"), ("source_id", "baseline"),
                            ("value", "1.1"), ("value", True), ("value", "NaN"),
                            ("evidence_sha256", "no"), ("available_at", "2026-12-01T01:00:00")):
            with self.subTest(field=name, value=value):
                bad = deepcopy(c)
                bad[0][name] = value
                with self.assertRaises(ValueError):
                    score(plan, bad, b, o)
        with self.assertRaises(ValueError):
            score(plan, [c[0], c[0]], b, o)

    def test_audit_confusion(self):
        plan, c, b, o = fixture("food.assay_batch_link")
        r = score(plan, c, b, o)
        self.assertEqual(r["candidate_confusion"], dict(hit=1, missed_review=0, false_review=0, correct_clear=1))
        self.assertEqual(r["baseline_confusion"], dict(hit=0, missed_review=1, false_review=1, correct_clear=0))

    def test_declared_field_not_validation(self):
        plan, c, b, o = fixture("grid.warning_outcome")
        plan["data_mode"] = "field"
        r = score(plan, c, b, o)
        for label in ("field_validation", "source_authenticity", "prospective_execution"):
            self.assertEqual(r[label], "not_established")


if __name__ == "__main__":
    unittest.main()
