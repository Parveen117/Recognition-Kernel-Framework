"""Offline matched evaluation against an explicitly pinned target population.

This does not generate predictions, authenticate source records, or certify
chronology. Field mode is an input declaration. No server or database is changed.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

from .application_reports import BINARY_APPS, FORECAST_APPS
from .contracts import catalog

VERSION = "recognition-matched-benchmark-1"
LIMIT = 10000
IDS = {row["id"] for row in catalog()}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]{0,18})(?:\.[0-9]{1,12})?\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, expected):
    require(type(value) is dict and set(value) == set(expected.split()),
            "unexpected or missing fields")


def identifier(value):
    require(type(value) is str and ID.fullmatch(value), "invalid identifier")
    return value


def timestamp(value):
    require(type(value) is str and 20 <= len(value) <= 40 and value[10] == "T",
            "invalid timestamp")
    result = datetime.fromisoformat(value)
    require(result.utcoffset() is not None, "timezone required")
    return result.astimezone(timezone.utc)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def metric(app_id):
    require(type(app_id) is str and app_id in IDS, "unknown application")
    return ("brier" if app_id in BINARY_APPS else "mae" if app_id in FORECAST_APPS
            else "decision_error_rate")


def number(value):
    require(type(value) is str and NUMBER.fullmatch(value), "invalid bounded decimal")
    result = Fraction(value)
    require(abs(result) <= 10**18, "number out of range")
    return result


def reading(value, kind, truth):
    if kind == "decision_error_rate" or (kind == "brier" and truth):
        require(type(value) is bool, "boolean label required")
        return Fraction(int(value))
    result = number(value)
    if kind == "brier":
        require(0 <= result <= 1, "probability out of range")
    return result


def rational(value):
    return None if value is None else {"numerator": value.numerator, "denominator": value.denominator}


def evaluate(plan, expected_plan_sha256, candidate, baseline, observations, as_of):
    """Score matched rows only; missing/late rows remain visible in the denominator."""
    fields(plan, "version app_id data_mode unit frozen_at candidate_id baseline_id observation_id protocol_sha256 targets")
    require(type(expected_plan_sha256) is str and SHA.fullmatch(expected_plan_sha256)
            and digest(plan) == expected_plan_sha256, "plan digest mismatch")
    require(plan["version"] == VERSION, "unsupported version")
    kind = metric(plan["app_id"])
    require(type(plan["protocol_sha256"]) is str and SHA.fullmatch(plan["protocol_sha256"]),
            "invalid protocol digest")
    require(plan["data_mode"] in ("synthetic", "field"), "invalid data mode")
    unit = identifier(plan["unit"])
    if kind != "mae":
        require(unit == "1", "dimensionless score requires unit 1")
    else:
        expected_units = {"food_security.crop_forecast_error": "t",
                          "water.groundwater_forecast_error": "cm"}
        require(unit == expected_units.get(plan["app_id"], unit), "wrong target unit")
    sources = [identifier(plan[k]) for k in ("candidate_id", "baseline_id", "observation_id")]
    require(len(set(sources)) == 3, "distinct model/reference identities required")
    frozen = timestamp(plan["frozen_at"])
    now = timestamp(as_of)
    require(frozen <= now, "plan after report clock")
    require(type(plan["targets"]) is list and 0 < len(plan["targets"]) <= LIMIT,
            "invalid cohort size")
    targets = {}
    for t in plan["targets"]:
        fields(t, "id target_at")
        key, date = identifier(t["id"]), timestamp(t["target_at"])
        require(key not in targets and frozen < date, "duplicate or pre-plan target")
        targets[key] = date

    def bind(rows, source, truth):
        require(type(rows) is list and len(rows) <= len(targets), "invalid record count")
        result = {}
        for row in rows:
            fields(row, "target_id source_id evidence_sha256 available_at value")
            key = identifier(row["target_id"])
            require(key in targets and key not in result, "unknown or duplicate target")
            require(row["source_id"] == source, "wrong source identity")
            require(type(row["evidence_sha256"]) is str and SHA.fullmatch(row["evidence_sha256"]),
                    "invalid evidence reference")
            when = timestamp(row["available_at"])
            require(frozen <= when <= now, "record outside evaluation clock")
            if truth or kind == "decision_error_rate":
                require(when >= targets[key], "audit/observation before target")
            else:
                require(when < targets[key], "forecast available too late")
            value = reading(row["value"], kind, truth)
            if plan["app_id"] in {"food_security.crop_forecast_error", "environment.air_quality_error"}:
                require(value >= 0, "negative target value")
            result[key] = (when, value)
        return result

    c, b, o = (bind(rows, source, truth) for rows, source, truth in
               zip((candidate, baseline, observations), sources, (False, False, True)))
    counts = Counter(planned=len(targets), due=0, future=0, paired=0,
                     missing_candidate=0, missing_baseline=0, missing_observation=0,
                     chronology_conflict=0)
    sums = [Fraction(0), Fraction(0)]
    confusion = [{"hit": 0, "missed_review": 0, "false_review": 0, "correct_clear": 0}
                 for _ in range(2)]
    for key, date in targets.items():
        if date > now:
            counts["future"] += 1
            continue
        counts["due"] += 1
        for rows, label in ((c, "candidate"), (b, "baseline"), (o, "observation")):
            if key not in rows:
                counts["missing_" + label] += 1
        if key not in c or key not in b or key not in o:
            continue
        if max(c[key][0], b[key][0]) >= o[key][0]:
            counts["chronology_conflict"] += 1
            continue
        counts["paired"] += 1
        y = o[key][1]
        for index, rows in enumerate((c, b)):
            x = rows[key][1]
            loss = abs(x - y)
            sums[index] += loss**2 if kind == "brier" else loss
            if kind == "decision_error_rate":
                label = ("hit" if y else "false_review") if x else ("missed_review" if y else "correct_clear")
                confusion[index][label] += 1

    n = counts["paired"]
    complete = n > 0 and n == counts["due"] == counts["planned"]
    scores = [s / n if n else None for s in sums]
    comparison = "incomplete_cohort"
    if complete:
        comparison = ("candidate_lower_observed_loss" if scores[0] < scores[1] else
                      "baseline_lower_observed_loss" if scores[1] < scores[0] else "equal_observed_loss")
    return {"version": VERSION, "app_id": plan["app_id"], "metric": kind, "unit": unit,
            "data_mode_declared": plan["data_mode"], "as_of": now.isoformat(),
            "plan_sha256": expected_plan_sha256,
            "record_sha256": {"candidate": digest(candidate), "baseline": digest(baseline),
                              "observations": digest(observations)},
            "counts": dict(counts), "complete_cohort": complete,
            "due_pair_coverage": rational(Fraction(n, counts["due"]) if counts["due"] else None),
            "candidate_loss": rational(scores[0]), "baseline_loss": rational(scores[1]),
            "candidate_confusion": confusion[0] if kind == "decision_error_rate" else None,
            "baseline_confusion": confusion[1] if kind == "decision_error_rate" else None,
            "comparison": comparison, "field_validation": "not_established",
            "source_authenticity": "not_established", "prospective_execution": "not_established"}


def _unique(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, "duplicate JSON key")
        obj[k] = v
    return obj


def _read(path):
    with open(path, "rb") as stream:
        data = stream.read(16 * 1024 * 1024 + 1)
    require(len(data) <= 16 * 1024 * 1024, "input too large")
    return json.loads(data, object_pairs_hook=_unique,
                      parse_constant=lambda _: require(False, "nonfinite JSON"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--expected-plan-sha256", required=True)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--observations", required=True, type=Path)
    parser.add_argument("--as-of", required=True)
    args = parser.parse_args()
    try:
        report = evaluate(_read(args.plan), args.expected_plan_sha256, _read(args.candidate),
                          _read(args.baseline), _read(args.observations), args.as_of)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        parser.error("invalid benchmark input, evidence records or plan digest")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
