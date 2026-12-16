"""Pure, versioned reports of retained uploads for all thirty applications.

The caller supplies a complete application history and its snapshot checkpoint.
Completion lineage is resolved before selecting current records by event time.
These reports describe uploads, not an independently enumerated population. They
neither re-evaluate old decisions at a new clock nor establish source truth.
"""

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
import re

from .contracts import ValidationError, _parse_object, catalog, validate_policy


REPORT_VERSION = "recognition-application-report-1"
SUPPORTED_CONTRACT_VERSIONS = frozenset({"recognition-ops-1"})
MAX_RECORDS = 10000
OUTCOMES = ("hit", "missed_warning", "false_warning", "correct_quiet")
STATUSES = ("accepted", "needs_review", "insufficient_evidence")
REVIEW_DECISIONS = ("acknowledged", "investigating", "resolved")
MODES = ("prospectively_registered", "retrospective")
BINARY_APPS = frozenset({"climate.storm_outcome", "grid.warning_outcome",
                         "disaster.flood_warning_outcome"})
FORECAST_APPS = frozenset({"food_security.crop_forecast_error", "water.groundwater_forecast_error",
                           "finance.stress_forecast_error", "environment.air_quality_error"})
REFERENCE_APPS = frozenset({"food.assay_batch_link", "health.report_evidence_link", "ai.claim_source_link",
                            "agriculture.soil_sample_link", "research.calibration_link"})
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")

# The recognized result shape is pinned independently of future engine versions.
# Values are the review reason followed by the evaluated metric field names.
_EVALUATED = {
    "climate.model_spread": ("model_spread_exceeds_policy", "spread limit unit"),
    "food.cold_chain_excursion": ("excursion_exceeds_policy", "excursion_minutes excess_minutes"),
    "grid.capacity_change": ("capacity_loss_exceeds_policy", "capacity_loss limit unit temperature_difference_c"),
    "food_security.inventory_balance": ("inventory_shortfall", "remaining_stock unit"),
    "health.monitoring_gap": ("monitoring_gap_exceeds_policy", "gap_seconds"),
    "ai.sum_reconciliation": ("reconciliation_mismatch", "computed_total reported_total difference unit"),
    "water.paired_lab_difference": ("paired_difference_exceeds_policy", "absolute_difference limit unit"),
    "security.transcript_binding": ("transcript_digest_mismatch", "digest_matches"),
    "security.issuer_sequence": ("sequence_mismatch", "expected_sequence submitted_sequence"),
    "finance.duplicate_transaction_id": ("transaction_id_repeated", "previous_occurrences"),
    "disaster.slope_displacement": ("displacement_exceeds_policy", "displacement limit unit"),
    "agriculture.irrigation_excess": ("irrigation_exceeds_policy", "excess_volume unit"),
    "logistics.delivery_delay": ("delivery_delay_exceeds_policy", "delay_seconds"),
    "logistics.custody_sequence": ("sequence_mismatch", "expected_sequence submitted_sequence"),
    "research.product_reconciliation": ("reconciliation_mismatch", "computed_total reported_total difference unit"),
    "quantum.shot_reconciliation": ("reconciliation_mismatch", "computed_total reported_total difference unit"),
    "quantum.error_count_excess": ("error_count_exceeds_policy", "excess_count"),
    "environment.emissions_balance": ("reconciliation_mismatch", "computed_total reported_total difference unit"),
}
for _app_id in FORECAST_APPS:
    _EVALUATED[_app_id] = ("forecast_error_exceeds_policy", "absolute_error limit unit evaluation_mode")
for _app_id in REFERENCE_APPS:
    _EVALUATED[_app_id] = (None, "reference_present")

_BINARY_FIELDS = "outcome evaluation_mode lead_seconds forecast_window_start forecast_window_end"
_BINARY_PENDING = frozenset({"outcome_missing", "observation_pending", "forecast_window_open", "observation_stale"})
_INSUFFICIENT = {
    "source_unregistered": "", "source_subject_mismatch": "",
    "inputs_missing": "missing_fields", "policy_metadata_mismatch": "mismatched_fields",
}
_EXTRA_INSUFFICIENT = {
    "climate.model_spread": {"models_not_distinct": ""},
    "grid.capacity_change": {"capacity_protocol_mismatch": "", "capacity_temperature_mismatch": "temperature_difference_c"},
    "water.paired_lab_difference": {"laboratory_method_mismatch": ""},
    "security.transcript_binding": {"fixture_reference_unavailable": "", "fixture_digest_missing": ""},
    "logistics.delivery_delay": {"arrival_pending": ""},
    "quantum.error_count_excess": {"exposure_mismatch": ""},
}
for _app_id in REFERENCE_APPS:
    _EXTRA_INSUFFICIENT[_app_id] = {reason: "reference_present" for reason in (
        "reference_not_declared", "reference_unregistered", "reference_kind_mismatch", "reference_subject_unbound")}
for _app_id in BINARY_APPS:
    _EXTRA_INSUFFICIENT[_app_id] = {reason: _BINARY_FIELDS + (" observation_age_seconds" if reason == "observation_stale" else "")
                                   for reason in _BINARY_PENDING}

_SIGNED_METRICS = frozenset({"capacity_loss", "remaining_stock", "computed_total", "reported_total", "difference"})
_INTEGER_METRICS = frozenset({"expected_sequence", "submitted_sequence", "previous_occurrences", "excess_count"})
_FIXED_UNITS = {"health.monitoring_gap": "s", "logistics.delivery_delay": "s",
                "quantum.shot_reconciliation": "shot", "quantum.error_count_excess": "count"}


class ApplicationReportError(ValueError):
    """Safe, fixed diagnostics that never interpolate submitted evidence."""

    def __init__(self, code, field, message):
        self.code, self.field = code, field
        super().__init__(message)


def _fail(code, field, message):
    raise ApplicationReportError(code, field, message)


def _invalid(field="records"):
    _fail("invalid_application_history", field, "Retained application history does not match its recognized contract.")


def _identifier(value, field):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        _invalid(field)
    return value


def _datetime(value, field):
    try:
        if not isinstance(value, str) or not 20 <= len(value) <= 48 or value[10] != "T":
            raise ValueError
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        _fail("invalid_timestamp", field, "Use an ISO 8601 timestamp with an explicit UTC offset.")


def _utc(value):
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _number(value, *, signed=False, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, str)) or (integer and not isinstance(value, int)):
        _invalid("records.result.metrics")
    if isinstance(value, int) and value.bit_length() > 13600:
        _invalid("records.result.metrics")
    raw = str(value)
    # Products of up to 64 bounded inputs can legitimately exceed 1000 digits.
    if len(raw) > 4096 or not _DECIMAL.fullmatch(raw):
        _invalid("records.result.metrics")
    try:
        parsed = Decimal(raw)
    except InvalidOperation:
        _invalid("records.result.metrics")
    if not parsed.is_finite() or (not signed and parsed < 0):
        _invalid("records.result.metrics")
    return parsed


def _decimal_text(value):
    if not value:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _seconds(delta):
    with localcontext() as arithmetic:
        arithmetic.prec = 96
        return Decimal(delta.days * 86400 + delta.seconds) + Decimal(delta.microseconds) / Decimal(1000000)


def _profile_index(profiles, app_id, now):
    if isinstance(profiles, dict):
        if any(not isinstance(value, dict) or value.get("id") != key for key, value in profiles.items()):
            _invalid("profiles")
        profiles = list(profiles.values())
    if not isinstance(profiles, list):
        _invalid("profiles")
    indexed = {}
    for profile in profiles:
        if not isinstance(profile, dict) or profile.get("app_id") != app_id:
            _invalid("profiles")
        key = _identifier(profile.get("id"), "profiles.id")
        if key in indexed or not isinstance(profile.get("name"), str) or not profile["name"] or len(profile["name"]) > 120:
            _invalid("profiles")
        try:
            policy = validate_policy(app_id, profile.get("policy"))
        except ValidationError:
            _invalid("profiles.policy")
        if "created_at" in profile and _datetime(profile["created_at"], "profiles.created_at") > now:
            _invalid("profiles.created_at")
        indexed[key] = {"id": key, "name": profile["name"], "policy": policy,
                        "unit": policy.get("unit", _FIXED_UNITS.get(app_id))}
    return indexed


def _validate_result(record, descriptor, profile, parsed, missing):
    result = record.get("result")
    if (not isinstance(result, dict) or set(result) != {"contract_version", "status", "reason_codes", "metrics"}
            or not isinstance(result.get("contract_version"), str)
            or result["contract_version"] not in SUPPORTED_CONTRACT_VERSIONS):
        _invalid("records.result")
    status, reasons, metrics = result["status"], result["reason_codes"], result["metrics"]
    if (not isinstance(status, str) or status not in STATUSES or not isinstance(reasons, list) or len(reasons) != 1
            or not isinstance(reasons[0], str) or not isinstance(metrics, dict)):
        _invalid("records.result")
    reason, app_id = reasons[0], record["app_id"]
    if status == "insufficient_evidence":
        allowed = {**_INSUFFICIENT, **_EXTRA_INSUFFICIENT.get(app_id, {})}
        fields = allowed.get(reason)
        if fields is None:
            _invalid("records.result.reason_codes")
    elif app_id in BINARY_APPS:
        fields = _BINARY_FIELDS + " observation_age_seconds"
        if reason not in OUTCOMES:
            _invalid("records.result.reason_codes")
    else:
        review_reason, fields = _EVALUATED[app_id]
        expected = "registered_reference_present" if app_id in REFERENCE_APPS else "within_policy"
        if reason != (expected if status == "accepted" else review_reason):
            _invalid("records.result.reason_codes")
    if set(metrics) != set(fields.split()) or (missing and status != "insufficient_evidence"):
        _invalid("records.result.metrics")
    for key, value in metrics.items():
        if key in {"unit", "evaluation_mode", "outcome"}:
            if not isinstance(value, str):
                _invalid("records.result.metrics")
        elif key in {"reference_present", "digest_matches"}:
            if not isinstance(value, bool):
                _invalid("records.result.metrics")
        elif key in {"missing_fields", "mismatched_fields"}:
            permitted = {field["name"] for field in descriptor["inputs"]}
            if (not isinstance(value, list) or not value or any(not isinstance(item, str) or item not in permitted for item in value)
                    or len(set(value)) != len(value)):
                _invalid("records.result.metrics")
        elif key in {"forecast_window_start", "forecast_window_end"}:
            _datetime(value, "records.result.metrics")
        else:
            signed = key in _SIGNED_METRICS and (app_id != "quantum.shot_reconciliation" or key == "difference")
            _number(value, signed=signed,
                    integer=key in _INTEGER_METRICS or (app_id == "quantum.shot_reconciliation" and key != "unit"))
    if "unit" in metrics and metrics["unit"] != profile["unit"]:
        _invalid("records.result.metrics.unit")
    if reason == "inputs_missing" and metrics["missing_fields"] != missing:
        _invalid("records.result.metrics.missing_fields")
    if reason == "policy_metadata_mismatch":
        if any(key not in profile["policy"] or key not in parsed or str(parsed[key]) == str(profile["policy"][key])
               for key in metrics["mismatched_fields"]):
            _invalid("records.result.metrics.mismatched_fields")
    if app_id in FORECAST_APPS and status != "insufficient_evidence":
        with localcontext() as arithmetic:
            arithmetic.prec = 96
            expected_error = abs(parsed["forecast_value"] - parsed["observed_value"])
            limit = Decimal(profile["policy"]["max_error"])
        if (_number(metrics["absolute_error"]) != expected_error or _number(metrics["limit"]) != limit
                or metrics["evaluation_mode"] != "retrospective"
                or status != ("needs_review" if expected_error > limit else "accepted")
                or not parsed["prediction_issued_at"] <= parsed["target_at"] <= parsed["observed_at"]):
            _invalid("records.result.metrics")


def _validate_record(record, app_id, descriptor, profiles, now):
    required = {"id", "app_id", "profile_id", "subject", "occurred_at", "received_at", "sources", "inputs", "result"}
    optional = {"supersedes", "review", "superseded_by", "actor", "request_id", "payload_digest"}
    if not isinstance(record, dict) or required - record.keys() or record.keys() - required - optional or record["app_id"] != app_id:
        _invalid()
    for key in ("id", "profile_id", "subject"):
        _identifier(record[key], "records." + key)
    if record["profile_id"] not in profiles:
        _invalid("records.profile_id")
    occurred = _datetime(record["occurred_at"], "records.occurred_at")
    received = _datetime(record["received_at"], "records.received_at")
    if not occurred <= received <= now:
        _invalid("records.received_at")
    sources = record["sources"]
    if not isinstance(sources, list) or not 1 <= len(sources) <= 32:
        _invalid("records.sources")
    for source in sources:
        _identifier(source, "records.sources")
    if len(set(sources)) != len(sources):
        _invalid("records.sources")
    try:
        # Use the pinned engine's field parser without executing its operators,
        # reading sources or revisiting a historical decision at today's clock.
        parsed, missing = _parse_object(record["inputs"], descriptor["inputs"], "inputs", allow_missing=True)
    except ValidationError:
        _invalid("records.inputs")
    prospective = {"forecast_window_start", "forecast_window_end", "scheduled_arrival", "target_at"}
    if any(isinstance(value, datetime) and key not in prospective and value > occurred for key, value in parsed.items()):
        _invalid("records.inputs")
    _validate_result(record, descriptor, profiles[record["profile_id"]], parsed, missing)
    review = record.get("review")
    if review is not None:
        if (not isinstance(review, dict) or set(review) != {"id", "record_id", "decision", "note", "actor", "created_at"}
                or review.get("record_id") != record["id"] or review.get("decision") not in REVIEW_DECISIONS
                or review.get("actor") not in ("admin", "operator") or not isinstance(review.get("note"), str)
                or len(review["note"]) > 500):
            _invalid("records.review")
        _identifier(review["id"], "records.review.id")
        if not received <= _datetime(review["created_at"], "records.review.created_at") <= now:
            _invalid("records.review.created_at")
    return {"record": record, "parsed": parsed, "occurred": occurred, "received": received}


def _chains(indexed, descriptor):
    children = {}
    for key, item in indexed.items():
        record, parent_id = item["record"], item["record"].get("supersedes")
        if parent_id is None:
            continue
        _identifier(parent_id, "records.supersedes")
        if parent_id not in indexed or parent_id == key or parent_id in children:
            _invalid("records.supersedes")
        parent = indexed[parent_id]
        previous = parent["record"]
        if (not descriptor["completion_fields"] or previous["profile_id"] != record["profile_id"]
                or previous["subject"] != record["subject"] or previous["result"]["status"] != "insufficient_evidence"
                or item["occurred"] < parent["occurred"] or item["received"] < parent["received"]
                or not set(previous["sources"]).issubset(record["sources"])):
            _invalid("records.supersedes")
        frozen = (set(previous["inputs"]) | set(record["inputs"])) - set(descriptor["completion_fields"])
        if any(previous["inputs"].get(field) != record["inputs"].get(field) for field in frozen):
            _invalid("records.supersedes")
        children[parent_id] = key
    for key, item in indexed.items():
        if "superseded_by" in item["record"] and item["record"]["superseded_by"] != children.get(key):
            _invalid("records.superseded_by")
    chains, visited = [], set()
    for root in sorted(key for key, item in indexed.items() if item["record"].get("supersedes") is None):
        chain, current = [], root
        while current is not None:
            if current in visited:
                _invalid("records.supersedes")
            visited.add(current)
            chain.append(indexed[current])
            current = children.get(current)
        chains.append(chain)
    if len(visited) != len(indexed):
        _invalid("records.supersedes")
    return chains


def _validate_binary(item, origin, profile):
    record, inputs = item["record"], item["parsed"]
    result, metrics = record["result"], record["result"]["metrics"]
    if "outcome" not in metrics:
        return
    required = {"prediction", "observation", "forecast_window_start", "forecast_window_end", "warning_issued_at",
                "observed_at", "observation_complete"}
    if required - inputs.keys():
        _invalid("records.inputs")
    start, end, issued = (inputs[field] for field in ("forecast_window_start", "forecast_window_end", "warning_issued_at"))
    mode = "prospectively_registered" if origin["received"] <= start else "retrospective"
    lead = _seconds(start - issued)
    if (not issued <= start < end or lead < profile["policy"]["minimum_lead_seconds"]
            or metrics["evaluation_mode"] != mode or _number(metrics["lead_seconds"]) != lead
            or any(_datetime(metrics[field], "records.result.metrics") != inputs[field]
                   for field in ("forecast_window_start", "forecast_window_end"))):
        _invalid("records.result.metrics")
    observed = inputs["observed_at"]
    if observed is not None and observed < start:
        _invalid("records.inputs.observed_at")
    reason = result["reason_codes"][0]
    if result["status"] == "insufficient_evidence":
        if metrics["outcome"] != "pending" or reason not in _BINARY_PENDING:
            _invalid("records.result.metrics")
        if reason == "observation_pending" and inputs["observation_complete"]:
            _invalid("records.result")
        if reason == "outcome_missing" and (not inputs["observation_complete"] or (inputs["observation"] is not None and observed is not None)):
            _invalid("records.result")
        if reason not in {"observation_stale", "forecast_window_open"}:
            return
    if inputs["observation"] is None or observed is None or not inputs["observation_complete"] or observed < end:
        _invalid("records.inputs")
    age = _seconds(item["received"] - observed)
    if reason == "forecast_window_open":
        if item["received"] >= end:
            _invalid("records.result")
        return
    if _number(metrics["observation_age_seconds"]) != age:
        _invalid("records.result.metrics")
    if reason == "observation_stale":
        if age <= profile["policy"]["max_observation_age_seconds"]:
            _invalid("records.result")
        return
    expected = {(True, True): "hit", (False, True): "missed_warning", (True, False): "false_warning", (False, False): "correct_quiet"}[
        inputs["prediction"], inputs["observation"]]
    status = "accepted" if inputs["prediction"] == inputs["observation"] else "needs_review"
    if (metrics["outcome"] != expected or reason != expected or result["status"] != status
            or age > profile["policy"]["max_observation_age_seconds"]):
        _invalid("records.result")


def _is_pending(record):
    result = record["result"]
    return result["status"] == "insufficient_evidence" and (
        (record["app_id"] in BINARY_APPS and result["metrics"].get("outcome") == "pending")
        or (record["app_id"] == "logistics.delivery_delay" and result["reason_codes"] == ["arrival_pending"]))


def _counts(chains):
    current = [chain[-1]["record"] for chain in chains]
    statuses = Counter(record["result"]["status"] for record in current)
    retained = sum(len(chain) for chain in chains)
    reviewed = sum(record.get("review") is not None for record in current)
    pending = sum(_is_pending(record) for record in current)
    return {"retained": retained, "current": len(current), "superseded": retained - len(current),
            **{status: statuses[status] for status in STATUSES}, "pending": pending,
            "other_insufficient": statuses["insufficient_evidence"] - pending,
            "reviewed": reviewed, "unreviewed": len(current) - reviewed,
            "unreviewed_needs_review": sum(record["result"]["status"] == "needs_review" and record.get("review") is None for record in current)}


def _reviews(records):
    counted = Counter(record["review"]["decision"] if record.get("review") else "unreviewed" for record in records)
    return {key: counted[key] for key in ("unreviewed", *REVIEW_DECISIONS)}


def _ratio(numerator, denominator):
    return {"numerator": str(numerator), "denominator": str(denominator), "defined": denominator != 0}


def _metrics(app_id, records, unit):
    evaluated = [record for record in records if record["result"]["status"] != "insufficient_evidence"]
    if app_id in FORECAST_APPS:
        errors = [Decimal(record["result"]["metrics"]["absolute_error"]) for record in evaluated]
        with localcontext() as arithmetic:
            arithmetic.prec = 96  # 10000 bounded errors with at most 12 decimal places.
            total = sum(errors, Decimal(0))
        mean = Fraction(total) / len(errors) if errors else None
        return {"absolute_error": {"unit": unit, "count": len(errors), "sum": _decimal_text(total),
                                   "max": _decimal_text(max(errors)) if errors else None,
                                   "mean": {"numerator": str(mean.numerator), "denominator": str(mean.denominator)} if mean is not None else None}}
    if app_id in BINARY_APPS:
        counts = Counter(record["result"]["metrics"]["outcome"] for record in evaluated)
        pending = sum(_is_pending(record) for record in records)
        return {"outcomes": {outcome: counts[outcome] for outcome in OUTCOMES},
                "evaluated_denominator": len(evaluated), "pending": pending,
                "other_insufficient": len(records) - len(evaluated) - pending,
                "evaluation_modes": {mode: sum(record["result"]["metrics"].get("evaluation_mode") == mode for record in evaluated) for mode in MODES},
                "precision": _ratio(counts["hit"], counts["hit"] + counts["false_warning"]),
                "recall": _ratio(counts["hit"], counts["hit"] + counts["missed_warning"])}
    return {}


def build_application_report(app_id, records, profiles, now, checkpoint, profile_id=None, start=None, end=None):
    """Report current retained uploads, grouped by immutable profile/unit/version.

    ``records`` must contain all retained records for this application, including
    superseded ancestors and optional latest-review/superseded-by decorations.
    ``start`` is inclusive and ``end`` exclusive in UTC, applied only to each
    lineage's current leaf ``occurred_at``. Selected ancestors remain in retained
    counts even if their own timestamps fall outside that interval. ``pending``
    is explicitly a subset of ``insufficient_evidence``. No missing population
    members are fabricated, and a review never changes a stored evaluation.
    """
    descriptors = {entry["id"]: entry for entry in catalog()}
    if not isinstance(app_id, str) or app_id not in descriptors:
        _fail("unknown_application", "app_id", "Select a registered application contract.")
    descriptor = descriptors[app_id]
    current_time = _datetime(now, "generated_at")
    lower = _datetime(start, "start") if start is not None else None
    upper = _datetime(end, "end") if end is not None else None
    if lower is not None and upper is not None and lower >= upper:
        _fail("invalid_date_range", "filters", "The inclusive start must precede the exclusive end.")
    if (not isinstance(checkpoint, dict) or set(checkpoint) != {"count", "head"}
            or type(checkpoint["count"]) is not int or checkpoint["count"] < 0
            or not isinstance(checkpoint["head"], str) or not _DIGEST.fullmatch(checkpoint["head"])):
        _fail("invalid_checkpoint", "checkpoint", "Supply the snapshot's nonnegative count and SHA-256 head.")
    if not isinstance(records, list):
        _invalid()
    if len(records) > MAX_RECORDS:
        _fail("application_report_limit", "records", "Reports support at most 10000 retained records; no records were truncated.")
    profiles = _profile_index(profiles, app_id, current_time)
    if profile_id is not None and (not isinstance(profile_id, str) or profile_id not in profiles):
        _fail("profile_not_found", "profile_id", "Select a retained profile belonging to this application.")
    indexed = {}
    for record in records:
        item = _validate_record(record, app_id, descriptor, profiles, current_time)
        if record["id"] in indexed:
            _invalid("records.id")
        indexed[record["id"]] = item
    chains = _chains(indexed, descriptor)
    if app_id in BINARY_APPS:
        windows = {}
        for chain in chains:
            for item in chain:
                _validate_binary(item, chain[0], profiles[item["record"]["profile_id"]])
                inputs = item["parsed"]
                if "forecast_window_start" in inputs and "forecast_window_end" in inputs:
                    key = (item["record"]["subject"], inputs["forecast_window_start"], inputs["forecast_window_end"])
                    if key in windows and windows[key] != chain[0]["record"]["id"]:
                        _invalid("records.supersedes")
                    windows[key] = chain[0]["record"]["id"]
    selected = [chain for chain in chains if (profile_id is None or chain[-1]["record"]["profile_id"] == profile_id)
                and (lower is None or chain[-1]["occurred"] >= lower) and (upper is None or chain[-1]["occurred"] < upper)]
    grouped = {}
    for chain in selected:
        leaf = chain[-1]["record"]
        key = (leaf["profile_id"], profiles[leaf["profile_id"]]["unit"], leaf["result"]["contract_version"])
        grouped.setdefault(key, []).append(chain)
    groups = []
    for (key, unit, version), matching in sorted(grouped.items(), key=lambda item: (item[0][0], item[0][1] or "", item[0][2])):
        leaves = [chain[-1]["record"] for chain in matching]
        reasons = Counter(reason for record in leaves for reason in record["result"]["reason_codes"])
        groups.append({"profile_id": key, "profile_name": profiles[key]["name"], "unit": unit, "contract_version": version,
                       "policy": deepcopy(profiles[key]["policy"]), "counts": _counts(matching),
                       "reason_counts": dict(sorted(reasons.items())), "review_counts": _reviews(leaves),
                       "metrics": _metrics(app_id, leaves, unit)})
    return {"report_version": REPORT_VERSION, "app_id": app_id,
            "application": {key: descriptor[key] for key in ("id", "title", "domain", "boundary", "contract_version")},
            "generated_at": _utc(current_time), "checkpoint": deepcopy(checkpoint), "scope": "uploaded_records",
            "population_coverage": "unknown",
            "filters": {"profile_id": profile_id, "start": _utc(lower) if lower is not None else None,
                        "end": _utc(upper) if upper is not None else None, "time_field": "current_record.occurred_at",
                        "timezone": "UTC", "start_inclusive": True, "end_inclusive": False,
                        "lineage_resolved_before_filtering": True},
            "history": {"available_retained": len(records), "available_current": len(chains), "excluded_current": len(chains) - len(selected)},
            "counts": _counts(selected), "groups": groups,
            "status_labels": {"accepted": "within configured rule", "needs_review": "needs review",
                              "insufficient_evidence": "insufficient evidence", "pending": "pending outcome"},
            "count_semantics": {"retained": "Selected current records and all their superseded ancestors.",
                                "pending": "A subset of insufficient_evidence; other_insufficient contains its remaining records.",
                                "reviews": "Latest review on each current record; reviews do not change its retained evaluation."},
            "limitations": ["Results describe retained uploads only; no missing population members or population coverage are inferred.",
                            "Within configured rule does not establish source truth, field validation or general predictive accuracy.",
                            "The checkpoint identifies the caller's snapshot; independent retention is needed to detect a consistent rewrite."]}
