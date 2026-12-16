"""Cohort boundaries, complete denominators and retained-history regressions."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import unittest

from .contracts import evaluate
from .pilots import (CELL_STATUSES, PilotError, build_report, create_plan, iter_cells,
                     normalize_plan, validate_envelope, validate_stored_plan)


START = "2026-12-16T00:00:00Z"
END = "2026-12-16T02:00:00Z"
BEFORE = "2026-12-15T20:00:00Z"
AFTER = "2026-12-16T03:00:00Z"
CHECKPOINT = {"count": 4, "head": "a" * 64}


def pilot_plan(**changes):
    result = {"id": "grid-pilot", "name": "Synthetic complete-cohort control",
              "profile_id": "grid-policy", "subjects": ["asset-1", "asset-2"],
              "window_start": START, "window_end": END, "window_seconds": 3600,
              "data_mode": "synthetic", "event_definition": "A supplied synthetic outage label covering the entire window.",
              "forecast_source_id": "forecast-feed", "observation_source_id": "observation-feed"}
    result.update(changes)
    return result


def pilot_references():
    profile = {"id": "grid-policy", "app_id": "grid.warning_outcome", "name": "Explicit synthetic policy",
               "policy": {"minimum_lead_seconds": 60, "max_observation_age_seconds": 3600}}
    sources = {source_id: {"id": source_id, "kind": kind, "subject": None,
                           "reference": "synthetic:" + source_id, "digest": None,
                           "created_at": BEFORE, "actor": "admin"}
               for source_id, kind in (("forecast-feed", "forecast"), ("observation-feed", "observation"),
                                       ("other-source", "report"))}
    return profile, sources


def sealed_plan(created_at=BEFORE, **changes):
    profile, sources = pilot_references()
    return create_plan(pilot_plan(**changes), profile, sources, created_at, "admin")


def grid_record(record_id="record-1", *, subject="asset-1", window=0,
                prediction=True, observation=True, pending=False, parent=None):
    start = datetime(2026, 12, 16, tzinfo=timezone.utc) + timedelta(hours=window)
    end = start + timedelta(hours=1)
    iso = lambda timestamp: timestamp.isoformat().replace("+00:00", "Z")
    received = start - timedelta(minutes=30) if pending else end + timedelta(minutes=5)
    inputs = {"prediction": prediction, "observation": None if pending else observation,
              "forecast_window_start": iso(start), "forecast_window_end": iso(end),
              "warning_issued_at": iso(start - timedelta(hours=2)),
              "observed_at": None if pending else iso(received), "observation_complete": not pending}
    envelope = {"app_id": "grid.warning_outcome", "profile_id": "grid-policy", "subject": subject,
                "occurred_at": iso(received), "sources": ["forecast-feed"] if pending else ["forecast-feed", "observation-feed"],
                "inputs": inputs}
    if parent is not None:
        envelope["supersedes"] = parent["id"]
    profile, sources = pilot_references()
    result = evaluate(envelope, profile, {"now": iso(received), "sources": sources,
                                         "previous_records": [parent] if parent else []})
    return {**envelope, "id": record_id, "result": result, "received_at": iso(received), "actor": "operator"}


class PilotTests(unittest.TestCase):
    def report(self, records=(), now=AFTER, plan=None):
        return build_report(plan or sealed_plan(), list(records), now, CHECKPOINT)

    def assert_population_consistent(self, report):
        counts = report["counts"]
        self.assertEqual(len(report["cells"]), counts["planned"])
        self.assertEqual(sum(counts[key] for key in CELL_STATUSES), counts["planned"])
        self.assertEqual(sum(cell["due"] for cell in report["cells"]), counts["due"])
        self.assertEqual(sum(report["evaluation_modes"].values()), counts["evaluated"])
        self.assertEqual(sum(report["outcomes"].values()), counts["evaluated"])
        self.assertLessEqual(counts["evaluated"], counts["due"])
        self.assertTrue(all(cell["outcome"] is None for cell in report["cells"] if cell["status"] != "evaluated"))

    def test_plan_canonicalizes_offsets_subject_order_and_commitment(self):
        first = sealed_plan()
        equivalent = sealed_plan(subjects=["asset-2", "asset-1"],
                                 window_start="2026-12-16T05:30:00+05:30", window_end="2026-12-16T07:30:00+05:30")
        self.assertEqual(first, equivalent)
        self.assertEqual(first["registration_mode"], "prospectively_registered")
        self.assertEqual(len(list(iter_cells(first))), 4)
        self.assertNotEqual(first["plan_digest"], sealed_plan(event_definition="Another event definition.")["plan_digest"])
        with self.assertRaises(PilotError):
            validate_stored_plan({**first, "window_seconds": 1800})
        with self.assertRaises(PilotError):
            validate_stored_plan({**first, "registration_mode": "retrospective"})

    def test_plan_bounds_unknown_fields_and_exact_divisibility(self):
        invalid = ({"window_seconds": True}, {"window_seconds": "3600"}, {"window_seconds": 0},
                   {"window_seconds": 3599}, {"subjects": []}, {"subjects": ["asset-1", "asset-1"]},
                   {"subjects": ["asset-" + str(number) for number in range(101)]},
                   {"window_start": "2026-12-16T00:00:00"}, {"window_end": START},
                   {"window_end": "2026-12-16T02:00:00.000001Z"}, {"actor": "admin"},
                   {"data_mode": "verified-field"}, {"event_definition": "x" * 501},
                   {"observation_source_id": "forecast-feed"})
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(PilotError):
                normalize_plan(pilot_plan(**changes))
        maximum = normalize_plan(pilot_plan(subjects=["asset-1"], window_seconds=1, window_end="2026-12-16T00:33:20Z"))
        self.assertEqual(len(list(iter_cells(maximum))), 2000)
        with self.assertRaises(PilotError):
            normalize_plan(pilot_plan(subjects=["asset-1"], window_seconds=1, window_end="2026-12-16T00:33:21Z"))

    def test_registered_reference_kinds_and_subject_coverage_required(self):
        profile, sources = pilot_references()
        for bad_profile in (None, {**profile, "app_id": "ai.claim_source_link"}):
            with self.assertRaises(PilotError):
                create_plan(pilot_plan(), bad_profile, sources, BEFORE, "admin")
        for source_id, changes in (("forecast-feed", {"kind": "report"}),
                                   ("observation-feed", {"kind": "forecast"}),
                                   ("forecast-feed", {"subject": "asset-1"})):
            changed = deepcopy(sources)
            changed[source_id].update(changes)
            with self.assertRaises(PilotError):
                create_plan(pilot_plan(), profile, changed, BEFORE, "admin")
        for observation_kind in ("observation", "sensor", "report"):
            changed = deepcopy(sources)
            changed["observation-feed"]["kind"] = observation_kind
            changed["observation-feed"]["subject"] = "asset-1"
            create_plan(pilot_plan(subjects=["asset-1"]), profile, changed, BEFORE, "admin")

    def test_absent_and_future_population_are_explicit(self):
        future = self.report(now=BEFORE)
        self.assertEqual((future["counts"]["planned"], future["counts"]["scheduled"], future["counts"]["due"]), (4, 4, 0))
        self.assertIsNone(future["ratios"]["coverage"]["value"])
        due = self.report()
        self.assertEqual((due["counts"]["missing"], due["counts"]["evaluated"]), (4, 0))
        self.assertEqual(due["ratios"]["coverage"], {"numerator": 0, "denominator": 4, "value": "0"})
        self.assertEqual(due["outcomes"]["correct_quiet"], 0)
        for report in (future, due):
            self.assert_population_consistent(report)

    def test_partial_population_and_exact_ratio_denominators(self):
        record = grid_record()
        report = self.report([record])
        self.assertEqual(report["ratios"]["coverage"], {"numerator": 1, "denominator": 4, "value": "0.25"})
        self.assertEqual(report["ratios"]["precision"], {"numerator": 1, "denominator": 1, "value": "1"})
        self.assertEqual(report["counts"]["missing"], 3)
        self.assertFalse(report["gates"]["complete_due_coverage"])
        self.assert_population_consistent(report)
        thirds = self.report([record], plan=sealed_plan(subjects=["asset-1"], window_end="2026-12-16T03:00:00Z"))
        self.assertEqual(thirds["ratios"]["coverage"], {"numerator": 1, "denominator": 3, "value": "0.333333333333"})

    def test_four_outcomes_fill_the_frozen_population(self):
        records = [grid_record("hit"), grid_record("miss", subject="asset-2", prediction=False),
                   grid_record("false", window=1, observation=False),
                   grid_record("quiet", subject="asset-2", window=1, prediction=False, observation=False)]
        report = self.report(records)
        self.assertEqual(report["outcomes"], {"hit": 1, "missed_warning": 1, "false_warning": 1, "correct_quiet": 1})
        self.assertEqual(report["ratios"]["precision"]["value"], "0.5")
        self.assertEqual(report["ratios"]["recall"]["value"], "0.5")
        self.assertTrue(report["gates"]["complete_due_coverage"])
        self.assertEqual(report["evaluation_modes"]["retrospective"], 4)
        self.assertFalse(report["gates"]["field_validation_established"])
        self.assert_population_consistent(report)

    def test_pending_future_record_and_due_window_are_distinct(self):
        pending = grid_record(pending=True)
        report = self.report([pending], now=pending["received_at"])
        self.assertEqual((report["counts"]["pending"], report["counts"]["scheduled"], report["counts"]["due"]), (1, 3, 0))
        self.assert_population_consistent(report)
        after = self.report([pending])
        self.assertEqual((after["counts"]["pending"], after["counts"]["missing"], after["counts"]["due"]), (1, 3, 4))
        self.assertIsNone(after["ratios"]["recall"]["value"])
        self.assert_population_consistent(after)

    def test_supersession_leaf_only_and_prospective_vs_cohort_registration(self):
        pending = grid_record("pending", pending=True)
        completed = grid_record("completion", parent=pending)
        report = self.report([pending, completed])
        self.assertEqual((report["counts"]["evaluated"], report["counts"]["pending"]), (1, 0))
        self.assertEqual(report["evaluation_modes"]["prospectively_registered"], 1)
        self.assertEqual(report["cells"][0]["record_id"], "completion")
        self.assert_population_consistent(report)
        retrospective_plan = sealed_plan(created_at=AFTER, data_mode="field")
        late = self.report([pending, completed], plan=retrospective_plan)
        self.assertFalse(late["gates"]["cohort_registered_before_start"])
        self.assertTrue(late["gates"]["declared_field_data"])
        self.assertTrue(late["gates"]["all_evaluated_prospective"])
        self.assertFalse(late["gates"]["source_truth_verified"])

    def test_retained_outcome_is_not_recomputed_against_a_later_freshness_clock(self):
        record = grid_record()
        before = deepcopy(record)
        report = self.report([record], now="2027-12-16T03:00:00Z")
        self.assertEqual(report["counts"]["evaluated"], 1)
        self.assertEqual(record, before)
        self.assertEqual(report["checkpoint"], CHECKPOINT)

    def test_wrong_profile_source_or_outside_cohort_cannot_enter_confusion_counts(self):
        wrong_policy = grid_record()
        wrong_policy["profile_id"] = "another-policy"
        wrong_source = grid_record("other", subject="asset-2")
        wrong_source["sources"] = ["forecast-feed"]
        outside = grid_record("outside", subject="asset-outside")
        outside_window = grid_record("later", window=3)
        report = self.report([wrong_policy, wrong_source, outside, outside_window])
        self.assertEqual((report["counts"]["policy_mismatch"], report["counts"]["source_mismatch"], report["counts"]["evaluated"]), (1, 1, 0))
        self.assertEqual(report["counts"]["planned"], 4)
        self.assertFalse(report["gates"]["no_cell_mismatches"])
        self.assert_population_consistent(report)

    def test_ambiguous_roots_truncated_chains_and_changed_prediction_are_conflicts(self):
        first = grid_record()
        equivalent = deepcopy(first)
        equivalent.update(id="equivalent", profile_id="other-policy")
        equivalent["inputs"].update(forecast_window_start="2026-12-16T05:30:00+05:30",
                                     forecast_window_end="2026-12-16T06:30:00+05:30")
        report = self.report([first, equivalent])
        self.assertEqual((report["counts"]["conflict"], report["counts"]["evaluated"]), (1, 0))
        pending = grid_record("pending", pending=True)
        completion = grid_record("completion", parent=pending)
        self.assertEqual(self.report([completion])["counts"]["conflict"], 1)
        completion["inputs"]["prediction"] = False
        self.assertEqual(self.report([pending, completion])["counts"]["conflict"], 1)

    def test_forecast_source_cannot_be_added_only_after_the_observation(self):
        pending = grid_record("pending", pending=True)
        completion = grid_record("completion", parent=pending)
        pending["sources"] = ["other-source"]
        completion["sources"].append("other-source")
        report = self.report([pending, completion])
        self.assertEqual((report["counts"]["source_mismatch"], report["counts"]["evaluated"]), (1, 0))

    def test_malformed_retained_outcome_and_future_completion_are_not_counted(self):
        for alteration in ({"outcome": "correct_quiet"}, {"evaluation_mode": "prospectively_registered"}):
            record = grid_record()
            record["result"]["metrics"].update(alteration)
            self.assertEqual(self.report([record])["counts"]["conflict"], 1)
        record = grid_record()
        self.assertEqual(self.report([record], now=START)["counts"]["conflict"], 1)
        record["result"]["contract_version"] = "unknown-contract"
        self.assertEqual(self.report([record])["counts"]["conflict"], 1)

    def test_pilot_ingestion_gate_applies_to_completed_idempotent_results(self):
        plan = sealed_plan()
        record = grid_record()
        validate_envelope(plan, record, record["result"])
        record["sources"] = ["forecast-feed"]
        with self.assertRaises(PilotError) as error:
            validate_envelope(plan, record, record["result"])
        self.assertEqual(error.exception.code, "pilot_observation_source_missing")
        record["inputs"]["observation_complete"] = False
        with self.assertRaises(PilotError):
            validate_envelope(plan, record, record["result"])


if __name__ == "__main__":
    unittest.main()
