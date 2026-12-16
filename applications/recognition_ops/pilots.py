"""Immutable grid cohorts and complete-population reports over retained results.

A pilot fixes the population, policy and two evidence channels before a report is
calculated. Reports retain absent cells in the denominator. They do not rerun an
old decision against today's freshness clock or certify external source truth.
"""

from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import hashlib
import json
import re

REPORT_VERSION = "recognition-grid-pilot-1"
# Interpret explicitly reviewed retained formats. A future evaluator release
# must not silently change which historical decisions this report understands.
SUPPORTED_CONTRACT_VERSIONS = frozenset({"recognition-ops-1"})
GRID_APP = "grid.warning_outcome"
MAX_SUBJECTS = 100
MAX_CELLS = 2000
PLAN_FIELDS = frozenset({
    "id", "name", "profile_id", "subjects", "window_start", "window_end",
    "window_seconds", "data_mode", "event_definition", "forecast_source_id",
    "observation_source_id",
})
SERVER_FIELDS = frozenset({"created_at", "actor", "plan_digest", "registration_mode"})
OUTCOMES = ("hit", "missed_warning", "false_warning", "correct_quiet")
MODES = ("prospectively_registered", "retrospective")
CELL_STATUSES = ("evaluated", "missing", "pending", "scheduled", "policy_mismatch",
                 "source_mismatch", "conflict")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_COMPLETION_FIELDS = {"observation", "observed_at", "observation_complete"}


class PilotError(ValueError):
    def __init__(self, code, field, message):
        self.code = code
        self.field = field
        super().__init__(message)


def _fail(code, field, message):
    raise PilotError(code, field, message)


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def _identifier(value, field):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        _fail("invalid_identifier", field, "Use a valid identifier of at most 120 characters.")
    return value


def _text(value, field, maximum):
    if (not isinstance(value, str) or not value.strip() or len(value) > maximum
            or any(ord(char) < 32 and char not in "\n\t" for char in value)):
        _fail("invalid_text", field, "Use nonempty text within the permitted length.")
    return value


def _datetime(value, field):
    try:
        if not isinstance(value, str) or not 20 <= len(value) <= 48 or value[10] != "T":
            raise ValueError
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError
        return result.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        _fail("invalid_datetime", field, "Use an ISO timestamp with an explicit UTC offset.")


def _utc(value):
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _microseconds(delta):
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def normalize_plan(plan):
    """Return a bounded, canonical plan; no caller-controlled server metadata."""
    if not isinstance(plan, dict) or set(plan) != PLAN_FIELDS:
        _fail("invalid_pilot_fields", "pilot", "Supply exactly the documented pilot plan fields.")
    value = deepcopy(plan)
    for field in ("id", "profile_id", "forecast_source_id", "observation_source_id"):
        _identifier(value[field], field)
    _text(value["name"], "name", 120)
    _text(value["event_definition"], "event_definition", 500)
    subjects = value["subjects"]
    if not isinstance(subjects, list) or not 1 <= len(subjects) <= MAX_SUBJECTS:
        _fail("invalid_pilot_subjects", "subjects", "Supply between one and 100 distinct subject IDs.")
    for subject in subjects:
        _identifier(subject, "subjects")
    if len(set(subjects)) != len(subjects):
        _fail("duplicate_pilot_subject", "subjects", "Each subject may appear only once in a pilot.")
    value["subjects"] = sorted(subjects)
    seconds = value["window_seconds"]
    if type(seconds) is not int or not 1 <= seconds <= 315537897600:
        _fail("invalid_window_seconds", "window_seconds", "Use a positive integer window length in seconds.")
    start = _datetime(value["window_start"], "window_start")
    end = _datetime(value["window_end"], "window_end")
    duration = _microseconds(end - start)
    step = seconds * 1_000_000
    if duration <= 0 or duration % step:
        _fail("invalid_pilot_window", "window_end", "The interval must contain an exact positive number of contiguous windows.")
    if duration // step * len(subjects) > MAX_CELLS:
        _fail("pilot_too_large", "subjects", "A pilot may contain at most 2000 subject-window cells.")
    value["window_start"], value["window_end"] = _utc(start), _utc(end)
    if value["data_mode"] not in ("synthetic", "field"):
        _fail("invalid_data_mode", "data_mode", "Declare synthetic or field data; this declaration does not verify source truth.")
    if value["forecast_source_id"] == value["observation_source_id"]:
        _fail("pilot_sources_not_distinct", "observation_source_id", "Forecast and observation must use distinct registered source IDs.")
    return value


def validate_references(plan, profile, sources):
    """Validate registry associations, not the authenticity of their contents."""
    if (not isinstance(profile, dict) or profile.get("id") != plan["profile_id"]
            or profile.get("app_id") != GRID_APP):
        _fail("pilot_profile_mismatch", "profile_id", "The pilot requires an existing power-grid warning profile.")
    for field, kinds in (("forecast_source_id", {"forecast"}),
                         ("observation_source_id", {"observation", "sensor", "report"})):
        source = sources.get(plan[field]) if isinstance(sources, dict) else None
        if not isinstance(source, dict) or source.get("id") != plan[field]:
            _fail("pilot_source_missing", field, "Register both pilot sources before creating the plan.")
        if source.get("kind") not in kinds:
            _fail("pilot_source_kind_mismatch", field, "The registered source kind does not match the pilot evidence channel.")
        if source.get("subject") is not None and any(subject != source["subject"] for subject in plan["subjects"]):
            _fail("pilot_source_subject_mismatch", field, "A source subject association must cover every planned subject.")


def plan_digest(plan):
    normalized = normalize_plan({field: plan[field] for field in PLAN_FIELDS})
    return hashlib.sha256(_canonical(normalized).encode("utf-8")).hexdigest()


def create_plan(plan, profile, sources, created_at, actor):
    value = normalize_plan(plan)
    validate_references(value, profile, sources)
    created = _datetime(created_at, "created_at")
    value.update(created_at=_utc(created), actor=actor, plan_digest=plan_digest(value),
                 registration_mode="prospectively_registered" if created <= _datetime(value["window_start"], "window_start") else "retrospective")
    return value


def validate_stored_plan(plan, profile=None, sources=None):
    if not isinstance(plan, dict) or set(plan) != PLAN_FIELDS | SERVER_FIELDS:
        _fail("invalid_stored_pilot", "pilot", "The retained pilot does not match the plan contract.")
    normalized = normalize_plan({field: plan[field] for field in PLAN_FIELDS})
    created = _datetime(plan["created_at"], "created_at")
    mode = "prospectively_registered" if created <= _datetime(normalized["window_start"], "window_start") else "retrospective"
    expected = {**normalized, "created_at": _utc(created), "actor": plan["actor"],
                "plan_digest": plan_digest(normalized), "registration_mode": mode}
    if plan["actor"] != "admin" or _canonical(plan) != _canonical(expected):
        _fail("invalid_stored_pilot", "pilot", "The retained pilot commitment or registration metadata does not match its contents.")
    if profile is not None or sources is not None:
        validate_references(normalized, profile, sources)


def iter_cells(plan):
    """Yield the complete population in window order, then sorted subject order."""
    start, end = (_datetime(plan[field], field) for field in ("window_start", "window_end"))
    step = timedelta(seconds=plan["window_seconds"])
    while start < end:
        following = start + step
        for subject in plan["subjects"]:
            yield subject, _utc(start), _utc(following)
        start = following


def _record_key(record):
    if record.get("app_id") != GRID_APP or not isinstance(record.get("inputs"), dict):
        return None
    inputs = record["inputs"]
    try:
        return (record["subject"], _utc(_datetime(inputs.get("forecast_window_start"), "inputs.forecast_window_start")),
                _utc(_datetime(inputs.get("forecast_window_end"), "inputs.forecast_window_end")))
    except (PilotError, KeyError, TypeError):
        return None


def validate_envelope(plan, envelope, result=None):
    """Pilot batch gate, applied both before ingestion and to retained replays."""
    if envelope.get("app_id") != GRID_APP or envelope.get("profile_id") != plan["profile_id"]:
        _fail("pilot_profile_mismatch", "profile_id", "The record must use the pilot's frozen grid profile.")
    key = _record_key(envelope)
    if key is None or key not in set(iter_cells(plan)):
        _fail("record_outside_pilot", "inputs.forecast_window_start", "The subject and exact window must belong to the frozen pilot population.")
    sources = envelope.get("sources")
    if not isinstance(sources, list) or plan["forecast_source_id"] not in sources:
        _fail("pilot_forecast_source_missing", "sources", "Declare the pilot forecast source on every imported record.")
    complete = envelope["inputs"].get("observation_complete") is True
    evaluated = isinstance(result, dict) and result.get("status") in {"accepted", "needs_review"}
    if (complete or evaluated) and plan["observation_source_id"] not in sources:
        _fail("pilot_observation_source_missing", "sources", "A completed observation requires the pilot observation source.")


def _ratio(numerator, denominator):
    if not denominator:
        return {"numerator": numerator, "denominator": denominator, "value": None}
    with localcontext() as arithmetic:
        arithmetic.prec = 32
        value = (Decimal(numerator) / Decimal(denominator)).quantize(Decimal("0.000000000001"), rounding=ROUND_HALF_EVEN)
    text = format(value, "f").rstrip("0").rstrip(".")
    return {"numerator": numerator, "denominator": denominator, "value": text or "0"}


def _chain(leaf, by_id, group, record_keys):
    chain, seen = [], set()
    current = leaf
    while current is not None:
        if current["id"] in seen or record_keys.get(current["id"]) != record_keys.get(leaf["id"]):
            return None
        seen.add(current["id"])
        chain.append(current)
        parent_id = current.get("supersedes")
        if not parent_id:
            break
        parent = by_id.get(parent_id)
        if parent is None or parent.get("result", {}).get("status") != "insufficient_evidence":
            return None
        if parent.get("profile_id") != current.get("profile_id"):
            return None
        old = {key: value for key, value in parent["inputs"].items() if key not in _COMPLETION_FIELDS}
        new = {key: value for key, value in current["inputs"].items() if key not in _COMPLETION_FIELDS}
        if _canonical(old) != _canonical(new) or not set(parent.get("sources", [])).issubset(current.get("sources", [])):
            return None
        current = parent
    if seen != {record["id"] for record in group}:
        return None
    return chain


def _evaluated_details(record, origin, now, end):
    """Check retained result shape/order without re-evaluating its policy age."""
    inputs, result = record["inputs"], record["result"]
    metrics = result.get("metrics", {})
    outcome, mode = metrics.get("outcome"), metrics.get("evaluation_mode")
    if (result.get("contract_version") not in SUPPORTED_CONTRACT_VERSIONS or outcome not in OUTCOMES
            or mode not in MODES or type(inputs.get("prediction")) is not bool
            or type(inputs.get("observation")) is not bool or inputs.get("observation_complete") is not True):
        return None
    expected = {(True, True): "hit", (False, True): "missed_warning",
                (True, False): "false_warning", (False, False): "correct_quiet"}[
                    (inputs["prediction"], inputs["observation"])]
    expected_status = "accepted" if expected in {"hit", "correct_quiet"} else "needs_review"
    if outcome != expected or result.get("status") != expected_status:
        return None
    try:
        start = _datetime(inputs["forecast_window_start"], "forecast_window_start")
        observed = _datetime(inputs.get("observed_at"), "observed_at")
        occurred = _datetime(record.get("occurred_at"), "occurred_at")
        received = _datetime(record.get("received_at"), "received_at")
        issued = _datetime(inputs.get("warning_issued_at"), "warning_issued_at")
        original_received = _datetime(origin.get("received_at"), "received_at")
        expected_mode = "prospectively_registered" if original_received <= start else "retrospective"
        if not (issued <= start < end <= observed <= occurred <= received <= now) or expected_mode != mode:
            return None
        if any(_datetime(metrics.get(field), field) != _datetime(inputs[field], field)
               for field in ("forecast_window_start", "forecast_window_end")):
            return None
    except PilotError:
        return None
    return outcome, mode


def build_report(plan, records, now, checkpoint):
    """Pure complete-population projection of one verified database snapshot."""
    validate_stored_plan(plan)
    current = _datetime(now, "generated_at")
    keys = list(iter_cells(plan))
    planned = set(keys)
    by_id, record_keys, groups, children = {}, {}, defaultdict(list), defaultdict(list)
    for record in records:
        record_id = record["id"]
        if record_id in by_id:
            _fail("invalid_record_history", "records", "Retained record identifiers must be unique.")
        by_id[record_id] = record
        key = _record_key(record)
        record_keys[record_id] = key
        if key in planned:
            groups[key].append(record)
        if record.get("supersedes"):
            children[record["supersedes"]].append(record_id)
    cells, counts = [], Counter()
    outcomes = {name: 0 for name in OUTCOMES}
    modes = {name: 0 for name in MODES}
    for subject, start, end in keys:
        due = _datetime(end, "window_end") <= current
        counts["due"] += int(due)
        cell = {"subject": subject, "window_start": start, "window_end": end, "due": due,
                "status": "missing" if due else "scheduled", "record_id": None,
                "outcome": None, "evaluation_mode": None,
                "reason_codes": ["record_missing" if due else "window_not_due"]}
        group = groups[(subject, start, end)]
        leaves = [record for record in group if not children[record["id"]]]
        if group:
            cell.update(status="conflict", reason_codes=["conflicting_record_chains"])
            chain = _chain(leaves[0], by_id, group, record_keys) if len(leaves) == 1 else None
            if chain is not None:
                leaf, origin = chain[0], chain[-1]
                cell["record_id"] = leaf["id"]
                if leaf.get("profile_id") != plan["profile_id"]:
                    cell.update(status="policy_mismatch", reason_codes=["pilot_profile_mismatch"])
                elif any(plan["forecast_source_id"] not in record.get("sources", []) for record in chain):
                    cell.update(status="source_mismatch", reason_codes=["pilot_forecast_source_missing"])
                elif leaf.get("result", {}).get("status") == "insufficient_evidence":
                    cell.update(status="pending", reason_codes=list(leaf["result"].get("reason_codes", [])) or ["observation_pending"])
                elif plan["observation_source_id"] not in leaf.get("sources", []):
                    cell.update(status="source_mismatch", reason_codes=["pilot_observation_source_missing"])
                else:
                    details = _evaluated_details(leaf, origin, current, _datetime(end, "window_end"))
                    if details is None:
                        cell["reason_codes"] = ["invalid_retained_outcome"]
                    else:
                        outcome, mode = details
                        cell.update(status="evaluated", outcome=outcome, evaluation_mode=mode,
                                    reason_codes=list(leaf["result"].get("reason_codes", [])))
                        outcomes[outcome] += 1
                        modes[mode] += 1
        counts[cell["status"]] += 1
        cells.append(cell)
    counts = {"planned": len(cells), "due": counts["due"], **{status: counts[status] for status in CELL_STATUSES}}
    ratios = {
        "coverage": _ratio(counts["evaluated"], counts["due"]),
        "precision": _ratio(outcomes["hit"], outcomes["hit"] + outcomes["false_warning"]),
        "recall": _ratio(outcomes["hit"], outcomes["hit"] + outcomes["missed_warning"]),
    }
    gates = {
        "integrity_verified": True,
        "has_due_cells": counts["due"] > 0,
        "complete_due_coverage": counts["due"] > 0 and counts["evaluated"] == counts["due"],
        "no_cell_mismatches": not any(counts[status] for status in ("policy_mismatch", "source_mismatch", "conflict")),
        "cohort_registered_before_start": plan["registration_mode"] == "prospectively_registered",
        "all_evaluated_prospective": counts["evaluated"] > 0 and modes["prospectively_registered"] == counts["evaluated"],
        "declared_field_data": plan["data_mode"] == "field",
        "source_truth_verified": False,
        "field_validation_established": False,
    }
    return {"report_version": REPORT_VERSION, "pilot": deepcopy(plan), "plan_digest": plan["plan_digest"],
            "generated_at": _utc(current), "checkpoint": deepcopy(checkpoint), "counts": counts,
            "outcomes": outcomes, "ratios": ratios, "evaluation_modes": modes, "cells": cells,
            "gates": gates, "ratio_decimal_places": 12,
            "scope": "Complete declared cohort; retained rule outcomes and registered references only. Field mode is a declaration. Source truth and independent field validation are not established."}
