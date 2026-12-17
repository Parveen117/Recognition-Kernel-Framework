"""Outcome-aware, read-only learning over retained application observations.

This is an explicitly admitted classical learning adapter. Its carrier retains
the source prediction, observed response, named policy, group identity and
ordered evidence; forgetting the adaptive channel recovers the unchanged
reconciliation records. It does not construct the full native lambda carrier.

Historical predictions use only outcomes available strictly before their issue
time. Equal availability times form one commutative update batch. UTC timestamps
are supplied operational metadata, not proof of when a system actually learned.
No learned value replaces a stored forecast, policy, threshold or decision.
"""

from collections import defaultdict
from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
import hashlib
import json
import re

from .application_reports import (
    ApplicationReportError, BINARY_APPS, FORECAST_APPS, MAX_RECORDS,
    _datetime, _decimal_text, _utc, build_application_report,
)
from .contracts import MAX_NUMBER, ValidationError, _decimal, _parse_object, catalog


REPORT_VERSION = "recognition-learning-1"
STATE_VERSION = "recognition-ewma-1"
QUANTUM = Decimal("0.000000000001")
MAX_MIN_HISTORY = 1000
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_PENDING = {"observation_pending", "outcome_missing", "forecast_window_open"}
_COUNT_KEYS = ("retained", "current", "superseded", "eligible", "evaluated",
               "pending", "excluded", "warmup", "scored", "updates")


class LearningError(ApplicationReportError):
    """Safe diagnostics: never include submitted values in error messages."""


def _fail(code, field, message):
    raise LearningError(code, field, message)


def _hash(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _quantize(value):
    return value.quantize(QUANTUM, rounding=ROUND_HALF_EVEN)


def _config(learning_rate, min_history):
    # Fixed precision here and in replay prevents ambient Decimal settings from
    # changing a reproducible model. Float input is intentionally unsupported.
    if isinstance(learning_rate, bool) or not isinstance(learning_rate, (str, int)):
        _fail("invalid_learning_rate", "learning_rate", "Use a decimal learning rate greater than zero and at most one.")
    try:
        rate = _decimal(learning_rate, "learning_rate")
    except (ValidationError, InvalidOperation):
        _fail("invalid_learning_rate", "learning_rate", "Use a decimal learning rate with at most twelve decimal places.")
    if not 0 < rate <= 1:
        _fail("invalid_learning_rate", "learning_rate", "Use a decimal learning rate greater than zero and at most one.")
    if type(min_history) is not int or not 0 <= min_history <= MAX_MIN_HISTORY:
        _fail("invalid_min_history", "min_history", "Minimum history must be an integer from zero through 1000.")
    return rate, {"learning_rate": _decimal_text(rate), "min_history": min_history,
                  "quantization": _decimal_text(QUANTUM), "rounding": "ROUND_HALF_EVEN",
                  "update_unit": "availability_timestamp_batch",
                  "availability_rule": "observed_at strictly before prediction issue time"}


def learning_catalog():
    """Declare where existing contracts actually supply a learnable outcome."""
    result = []
    for descriptor in catalog():
        app_id = descriptor["id"]
        if app_id in FORECAST_APPS:
            kind, reason = "numeric_forecast", "Learn a bounded bias correction from earlier supplied forecast outcomes."
        elif app_id in BINARY_APPS:
            kind, reason = "binary_outcome", "Estimate event probability conditional on the supplied warning using earlier complete outcomes."
        else:
            kind, reason = "deterministic", "This contract checks arithmetic, evidence, sequence or an explicit rule; it has no independent prediction target to learn."
        result.append({"id": app_id, "title": descriptor["title"], "domain": descriptor["domain"],
                       "supported": kind != "deterministic", "kind": kind, "reason": reason})
    return result


def _identity(app_id, record, profile, kind):
    return {"app_id": app_id, "profile_id": record["profile_id"],
            "subject": record["subject"],
            "model_id": record["inputs"].get("model_id") if kind == "numeric_forecast" else None,
            "unit": profile["policy"].get("unit"),
            "contract_version": record["result"]["contract_version"], "kind": kind}


def _initial_state(kind, app_id, rate, history_digest):
    nonnegative = app_id in {"food_security.crop_forecast_error", "environment.air_quality_error"}
    state = {"state_version": STATE_VERSION, "kind": kind, "learning_rate": _decimal_text(rate),
             "updates": 0, "update_batches": 0, "last_observed_at": None,
             "history_digest": history_digest}
    if kind == "numeric_forecast":
        state.update(bias="0", lower_bound="0" if nonnegative else "-1000000000000000000",
                     upper_bound="1000000000000000000")
    else:
        state.update(probabilities={"false": "0", "true": "1"},
                     channel_updates={"false": 0, "true": 0})
    return state


def _candidate(state, baseline):
    if state["kind"] == "numeric_forecast":
        candidate = baseline + Decimal(state["bias"])
        candidate = min(Decimal(state["upper_bound"]), max(Decimal(state["lower_bound"]), candidate))
        return _quantize(candidate), state["updates"]
    channel = "true" if baseline == 1 else "false"
    return Decimal(state["probabilities"][channel]), state["channel_updates"][channel]


def _update(state, batch, rate):
    """One time batch; records at one availability time have no imposed order."""
    if state["kind"] == "numeric_forecast":
        mean_residual = sum((row["label"] - row["baseline"] for row in batch), Decimal(0)) / len(batch)
        state["bias"] = _decimal_text(_quantize((1 - rate) * Decimal(state["bias"]) + rate * mean_residual))
    else:
        for warning, channel in ((Decimal(0), "false"), (Decimal(1), "true")):
            matching = [row for row in batch if row["baseline"] == warning]
            if matching:
                mean_label = sum((row["label"] for row in matching), Decimal(0)) / len(matching)
                previous = Decimal(state["probabilities"][channel])
                state["probabilities"][channel] = _decimal_text(_quantize((1 - rate) * previous + rate * mean_label))
                state["channel_updates"][channel] += len(matching)
    state["updates"] += len(batch)
    state["update_batches"] += 1
    state["last_observed_at"] = _utc(batch[0]["observed"])


def _state_digest(group_id, state):
    return _hash({"report_version": REPORT_VERSION, "group_id": group_id, "state": state})


def _metric_summary(kind, scored):
    primary = "mean_absolute_error" if kind == "numeric_forecast" else "brier_score"
    if not scored:
        return {"primary": primary, "baseline": None, "adaptive": None, "difference": None,
                "comparison": "insufficient_data", "count": 0,
                "baseline_sum": "0", "adaptive_sum": "0"}
    baseline_sum = sum((row[0] for row in scored), Decimal(0))
    adaptive_sum = sum((row[1] for row in scored), Decimal(0))
    difference_sum = baseline_sum - adaptive_sum
    return {"primary": primary, "baseline": _decimal_text(baseline_sum / len(scored)),
            "adaptive": _decimal_text(adaptive_sum / len(scored)),
            "difference": _decimal_text(difference_sum / len(scored)),
            "comparison": "improved" if difference_sum > 0 else "worse" if difference_sum < 0 else "equal",
            "count": len(scored), "baseline_sum": _decimal_text(baseline_sum),
            "adaptive_sum": _decimal_text(adaptive_sum)}


def _replay(group, rate, min_history):
    rows = sorted(group.pop("_rows"), key=lambda row: (row["issued"], row["target"], row["origin_id"]))
    labels = sorted((row for row in rows if row["label"] is not None),
                    key=lambda row: (row["observed"], row["issued"], row["target"], row["origin_id"]))
    history_digest = _hash([row["provenance"] for row in labels])
    state = _initial_state(group["kind"], group["app_id"], rate, history_digest)
    batches = []
    for row in labels:
        if not batches or batches[-1][0]["observed"] != row["observed"]:
            batches.append([])
        batches[-1].append(row)
    next_batch, trajectory, scored = 0, [], []
    counts = group["counts"]
    for row in rows:
        while next_batch < len(batches) and batches[next_batch][0]["observed"] < row["issued"]:
            _update(state, batches[next_batch], rate)
            next_batch += 1
        prediction, trained = _candidate(state, row["baseline"])
        baseline_loss = adaptive_loss = None
        do_score = row["label"] is not None and trained >= min_history
        if row["label"] is not None:
            baseline_loss, adaptive_loss = abs(row["baseline"] - row["label"]), abs(prediction - row["label"])
            if group["kind"] == "binary_outcome":
                baseline_loss, adaptive_loss = baseline_loss ** 2, adaptive_loss ** 2
            counts["scored" if do_score else "warmup"] += 1
            if do_score:
                scored.append((baseline_loss, adaptive_loss))
        trajectory.append({"record_id": row["record_id"], "origin_record_id": row["origin_id"],
                           "issued_at": _utc(row["issued"]), "target_at": _utc(row["target"]),
                           "observed_at": _utc(row["observed"]) if row["observed"] is not None else None,
                           "baseline": _decimal_text(row["baseline"]), "adaptive": _decimal_text(prediction),
                           "observation": _decimal_text(row["label"]) if row["label"] is not None else None,
                           "trained_on_count": trained, "scored": do_score,
                           "status": "evaluated" if row["label"] is not None else "pending",
                           "baseline_loss": _decimal_text(baseline_loss) if baseline_loss is not None else None,
                           "adaptive_loss": _decimal_text(adaptive_loss) if adaptive_loss is not None else None})
    # The final state may use every complete outcome in this validated snapshot;
    # these later updates never alter any already-produced historical prediction.
    while next_batch < len(batches):
        _update(state, batches[next_batch], rate)
        next_batch += 1
    counts["updates"] = state["updates"]
    group.update(metrics=_metric_summary(group["kind"], scored), trajectory=trajectory,
                 state=state, state_digest=_state_digest(group["id"], state))
    return group


def build_learning_report(app_id, records, profiles, now, checkpoint, *,
                          profile_id=None, learning_rate="0.2", min_history=5):
    """Evaluate an adaptive channel against the same retained source forecasts.

    No random split, hyperparameter search or automatic promotion is performed.
    ``observed_at`` controls learning availability, strictly before issue time.
    Final states are retrospective reconstructions from the verified snapshot.
    """
    with localcontext() as arithmetic:
        arithmetic.prec = 96
        arithmetic.rounding = ROUND_HALF_EVEN
        rate, config = _config(learning_rate, min_history)
        # Validate the entire history before filtering or deriving any learning
        # rows. This includes malformed excluded records and completion lineage.
        checked = build_application_report(app_id, records, profiles, now, checkpoint, profile_id=profile_id)
        entry = next(item for item in learning_catalog() if item["id"] == app_id)
        eligibility = {key: entry[key] for key in ("supported", "kind", "reason")}
        descriptor = next(item for item in catalog() if item["id"] == app_id)
        profile_index = profiles if isinstance(profiles, dict) else {item["id"]: item for item in profiles}
        indexed = {record["id"]: record for record in records}
        children = {record["supersedes"]: record["id"] for record in records if record.get("supersedes") is not None}
        leaves = [record for record in records if record["id"] not in children and (profile_id is None or record["profile_id"] == profile_id)]
        counts = {key: 0 for key in _COUNT_KEYS}
        counts.update(retained=checked["counts"]["retained"], current=len(leaves),
                      superseded=checked["counts"]["superseded"])
        grouped, seen_forecasts = {}, set()
        excluded = []
        for record in leaves:
            origin, retained_count = record, 1
            while origin.get("supersedes") is not None:
                origin = indexed[origin["supersedes"]]
                retained_count += 1
            if not eligibility["supported"]:
                counts["excluded"] += 1
                excluded.append({"record_id": record["id"], "reason": "deterministic_contract"})
                continue
            parsed, missing = _parse_object(record["inputs"], descriptor["inputs"], "inputs", allow_missing=True)
            profile = profile_index[record["profile_id"]]
            kind = eligibility["kind"]
            prediction_keys = {"forecast_value", "prediction_issued_at", "target_at", "model_id", "unit"} if kind == "numeric_forecast" else {
                "prediction", "warning_issued_at", "forecast_window_start", "forecast_window_end"}
            if prediction_keys - parsed.keys():
                counts["excluded"] += 1
                excluded.append({"record_id": record["id"], "reason": "prediction_inputs_missing"})
                continue
            identity = _identity(app_id, record, profile, kind)
            group_id = _hash(identity)
            if group_id not in grouped:
                grouped[group_id] = {**identity, "id": group_id, "profile_name": profile["name"],
                                     "counts": {key: 0 for key in _COUNT_KEYS}, "_rows": []}
            group = grouped[group_id]
            group["counts"]["retained"] += retained_count
            group["counts"]["current"] += 1
            group["counts"]["superseded"] += retained_count - 1
            issued = parsed["prediction_issued_at"] if kind == "numeric_forecast" else parsed["warning_issued_at"]
            target = parsed["target_at"] if kind == "numeric_forecast" else parsed["forecast_window_end"]
            if kind == "numeric_forecast":
                identity_key = (group_id, target)
                if identity_key in seen_forecasts:
                    _fail("ambiguous_forecast_identity", "records", "A learning group contains multiple numerical forecasts for one target; retain one declared forecast identity per target.")
                seen_forecasts.add(identity_key)
            status = record["result"]["status"]
            pending = (kind == "binary_outcome" and status == "insufficient_evidence"
                       and record["result"]["reason_codes"][0] in _PENDING
                       and record["result"]["metrics"].get("outcome") == "pending")
            if status == "insufficient_evidence" and not pending:
                counts["excluded"] += 1
                group["counts"]["excluded"] += 1
                excluded.append({"record_id": record["id"], "reason": record["result"]["reason_codes"][0]})
                continue
            # The immutable policy identifies comparable numerical targets.
            # An inconsistent accepted record must not silently enter a model.
            if kind == "numeric_forecast" and any(key in parsed and str(parsed[key]) != str(value)
                                                   for key, value in profile["policy"].items() if key != "max_error"):
                _fail("incompatible_learning_metadata", "records", "A numerical forecast does not match the retained policy's comparison metadata.")
            baseline = parsed["forecast_value"] if kind == "numeric_forecast" else Decimal(int(parsed["prediction"]))
            label = None if pending else parsed["observed_value"] if kind == "numeric_forecast" else Decimal(int(parsed["observation"]))
            observed = None if pending else parsed["observed_at"]
            group["_rows"].append({"record_id": record["id"], "origin_id": origin["id"],
                                   "issued": issued, "target": target, "observed": observed,
                                   "baseline": baseline, "label": label,
                                   "provenance": {"record": record, "origin_record_id": origin["id"]}})
            group["counts"]["eligible"] += 1
            group["counts"]["pending" if pending else "evaluated"] += 1
            counts["eligible"] += 1
            counts["pending" if pending else "evaluated"] += 1
        groups = [_replay(group, rate, min_history) for _, group in sorted(grouped.items())]
        for key in ("warmup", "scored", "updates"):
            counts[key] = sum(group["counts"][key] for group in groups)
        counts["groups"] = len(groups)
        return {"report_version": REPORT_VERSION, "app_id": app_id, "eligibility": eligibility,
                "mode": "historical_replay", "generated_at": checked["generated_at"],
                "checkpoint": deepcopy(checkpoint), "config": config, "counts": counts,
                "groups": groups, "excluded": sorted(excluded, key=lambda item: item["record_id"]),
                "filters": {"profile_id": profile_id}, "scope": "uploaded_records",
                "population_coverage": "unknown", "field_validation": "not_established",
                "auto_promoted": False,
                "limitations": [
                    "Historical replay uses supplied issue and observation timestamps; it does not establish prospective deployment or timestamp authenticity.",
                    "Only outcomes strictly earlier than each issue time train that prediction; pending and excluded records never become negative outcomes.",
                    "The same uploaded outcomes score both channels after the declared minimum history; population coverage and field benefit remain unestablished.",
                    "Model values use twelve decimal places; mean scores are calculated at precision 96 and exact sums/counts are retained.",
                    "A fixed rate is not optimized here; trying many rates on these outcomes requires a separate untouched evaluation set.",
                    "State digests identify local snapshots, not trusted timestamps or independent source truth. No policy, forecast or operating decision is automatically replaced.",
                ]}


def predict_from_state(group, baseline):
    """Preview one input from a server-rebuilt report group; never retain it.

    A digest detects accidental changes, not malicious replacement of both state
    and digest. The caller must rebuild the group from its verified local store.
    """
    with localcontext() as arithmetic:
        arithmetic.prec = 96
        arithmetic.rounding = ROUND_HALF_EVEN
        try:
            if not isinstance(group, dict) or not isinstance(group.get("state"), dict):
                raise ValueError
            state, group_id = group["state"], group["id"]
            if not isinstance(group_id, str) or not _DIGEST.fullmatch(group_id):
                raise ValueError
            expected = _state_digest(group_id, state)
            if group.get("state_digest") != expected or state.get("state_version") != STATE_VERSION:
                raise ValueError
            kind = state["kind"]
            if kind not in {"numeric_forecast", "binary_outcome"} or group.get("kind") != kind:
                raise ValueError
            if (type(state["updates"]) is not int or not 0 <= state["updates"] <= MAX_RECORDS
                    or type(state["update_batches"]) is not int or not 0 <= state["update_batches"] <= state["updates"]
                    or not isinstance(state["history_digest"], str) or not _DIGEST.fullmatch(state["history_digest"])):
                raise ValueError
            _config(state["learning_rate"], 0)
            if state["last_observed_at"] is not None:
                _datetime(state["last_observed_at"], "state.last_observed_at")
            if kind == "numeric_forecast":
                if group.get("app_id") not in FORECAST_APPS:
                    raise ValueError
                lower = "0" if group["app_id"] in {"food_security.crop_forecast_error", "environment.air_quality_error"} else "-1000000000000000000"
                if state["lower_bound"] != lower or state["upper_bound"] != "1000000000000000000":
                    raise ValueError
                bias = Decimal(state["bias"])
                if not bias.is_finite() or abs(bias) > 2 * MAX_NUMBER or bias.as_tuple().exponent < -12:
                    raise ValueError
            else:
                if group.get("app_id") not in BINARY_APPS:
                    raise ValueError
                if set(state["probabilities"]) != {"false", "true"} or set(state["channel_updates"]) != {"false", "true"}:
                    raise ValueError
                for channel in ("false", "true"):
                    value, count = Decimal(state["probabilities"][channel]), state["channel_updates"][channel]
                    if (not value.is_finite() or not 0 <= value <= 1 or value.as_tuple().exponent < -12
                            or type(count) is not int or not 0 <= count <= state["updates"]):
                        raise ValueError
                if sum(state["channel_updates"].values()) != state["updates"]:
                    raise ValueError
        except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
            _fail("invalid_learning_state", "group", "Rebuild the learning report before requesting a prediction preview.")
        if kind == "binary_outcome":
            if type(baseline) is not bool:
                _fail("invalid_learning_input", "baseline", "Supply the original warning as a JSON boolean.")
            value = Decimal(int(baseline))
        else:
            if isinstance(baseline, bool) or not isinstance(baseline, (str, int)):
                _fail("invalid_learning_input", "baseline", "Supply a bounded decimal string or integer forecast.")
            try:
                value = _decimal(baseline, "baseline")
            except ValidationError:
                _fail("invalid_learning_input", "baseline", "Supply a bounded forecast with at most twelve decimal places.")
            if value < Decimal(state["lower_bound"]):
                _fail("invalid_learning_input", "baseline", "Supply a forecast within the application's declared domain.")
        prediction, trained = _candidate(state, value)
        return {"baseline": _decimal_text(value), "adaptive": _decimal_text(prediction),
                "trained_on_count": trained, "state_digest": expected, "kind": kind}
