"""Locked, prospective outcome learning under the host's operational clock.

This additive classical adapter retains a source forecast, a learned channel,
their frozen model and the later observed response. Only earlier server-retained
outcomes of the same declared cohort train the next prediction. Projection onto
the original source channel leaves the existing reconciliation contracts intact.
The local clock and source declarations are not externally authenticated evidence.
"""

from copy import deepcopy
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import re

from .application_reports import BINARY_APPS, FORECAST_APPS, _datetime, _decimal_text, _utc
from .contracts import ValidationError as ContractError, _decimal, catalog, validate_policy
from .learning import (
    _config, _hash, _initial_state, _metric_summary, _state_digest, _update,
    learning_catalog, predict_from_state,
)


VERSION = "recognition-prospective-1"
LIMIT = 1_000
MODES = {"synthetic", "field"}
COUNTS = ("registered", "pending", "overdue", "completed", "scored", "warmup")
COMMON = {"profile_id", "subject", "data_mode", "baseline", "forecast_source_id", "observation_source_id"}
OPTIONS = {"learning_rate", "min_history", "model_id", "target_at", "window_start", "window_end"}
GUARDS = {"expected_count", "expected_head", "expected_state_digest", "expected_preview_digest"}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")


class ProspectiveError(ValueError):
    def __init__(self, code, field, message, *, conflict=False):
        self.code, self.field, self.conflict = code, field, conflict
        super().__init__(message)


def _fail(code, field, message, *, conflict=False):
    raise ProspectiveError(code, field, message, conflict=conflict)


def _identifier(value, field):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        _fail("invalid_identifier", field, "Use a valid identifier of at most 120 characters.")
    return value


def _time(value, field):
    try:
        return _utc(_datetime(value, field))
    except ValueError:
        _fail("invalid_datetime", field, "Use an ISO datetime with an explicit timezone.")


def _number(app_id, value, field):
    if not isinstance(value, str):
        _fail("invalid_prospective_number", field, "Use a bounded decimal string with at most twelve decimal places.")
    try:
        number = _decimal(value, field)
    except ContractError:
        _fail("invalid_prospective_number", field, "Use a bounded decimal string with at most twelve decimal places.")
    if app_id in {"food_security.crop_forecast_error", "environment.air_quality_error"} and number < 0:
        _fail("invalid_prospective_number", field, "This application requires a nonnegative value.")
    return _decimal_text(number)


def normalize_proposal(app_id, payload, *, registration=False):
    """Canonical request identity; intentionally does not consult today's clock."""
    if app_id not in FORECAST_APPS | BINARY_APPS:
        _fail("prospective_not_supported", "app_id", "Select one of the seven outcome-learning applications.")
    required = COMMON | (GUARDS if registration else set())
    if not isinstance(payload, dict) or not required <= payload.keys() or payload.keys() - required - OPTIONS:
        _fail("invalid_prospective_fields", "prediction", "Supply exactly the documented prediction fields.")
    value = deepcopy(payload)
    for field in ("profile_id", "subject", "forecast_source_id", "observation_source_id"):
        _identifier(value[field], field)
    if not isinstance(value["data_mode"], str) or value["data_mode"] not in MODES:
        _fail("invalid_data_mode", "data_mode", "Declare synthetic or field data.")
    if value["forecast_source_id"] == value["observation_source_id"]:
        _fail("prospective_sources_not_distinct", "observation_source_id", "Use distinct forecast and observation source IDs.")
    try:
        _, config = _config(value.get("learning_rate", "0.2"), value.get("min_history", 5))
    except ValueError as error:
        _fail(getattr(error, "code", "invalid_learning_configuration"), getattr(error, "field", "config"), str(error))
    value["learning_rate"], value["min_history"] = config["learning_rate"], config["min_history"]
    for field in ("model_id", "target_at", "window_start", "window_end"):
        if value.get(field) is None:
            value.pop(field, None)
    if app_id in FORECAST_APPS:
        if not {"model_id", "target_at"} <= value.keys() or {"window_start", "window_end"} & value.keys():
            _fail("invalid_forecast_target", "target_at", "A numerical forecast requires a model ID and one target timestamp.")
        _identifier(value["model_id"], "model_id")
        value["target_at"] = _time(value["target_at"], "target_at")
        value["baseline"] = _number(app_id, value["baseline"], "baseline")
    else:
        if not {"window_start", "window_end"} <= value.keys() or {"model_id", "target_at"} & value.keys():
            _fail("invalid_forecast_window", "window_start", "A warning requires its complete start and end window.")
        if type(value["baseline"]) is not bool:
            _fail("invalid_prospective_warning", "baseline", "Supply the original warning as a JSON boolean.")
        for field in ("window_start", "window_end"):
            value[field] = _time(value[field], field)
        if value["window_start"] >= value["window_end"]:
            _fail("invalid_forecast_window", "window_end", "The window end must follow its start.")
    if registration:
        if (type(value["expected_count"]) is not int or value["expected_count"] < 0
                or any(not isinstance(value[field], str) or not _DIGEST.fullmatch(value[field])
                       for field in ("expected_head", "expected_state_digest", "expected_preview_digest"))):
            _fail("invalid_prospective_checkpoint", "checkpoint", "Supply the complete reviewed ledger and model checkpoint.")
    return value


def normalize_outcome(prediction, payload):
    if not isinstance(payload, dict) or set(payload) != {"observation", "observed_at", "source_id"}:
        _fail("invalid_outcome_fields", "outcome", "Supply the observed value, availability timestamp and frozen observation source ID.")
    value = deepcopy(payload)
    _identifier(value["source_id"], "source_id")
    value["observed_at"] = _time(value["observed_at"], "observed_at")
    if prediction["kind"] == "numeric_forecast":
        value["observation"] = _number(prediction["app_id"], value["observation"], "observation")
    elif type(value["observation"]) is not bool:
        _fail("invalid_prospective_warning", "observation", "Supply the complete observed event as a JSON boolean.")
    return value


def group_identity(app_id, proposal, profile):
    kind = "numeric_forecast" if app_id in FORECAST_APPS else "binary_outcome"
    descriptor = next(item for item in catalog() if item["id"] == app_id)
    return {"app_id": app_id, "profile_id": proposal["profile_id"], "subject": proposal["subject"],
            "model_id": proposal.get("model_id"), "unit": profile["policy"].get("unit"),
            "contract_version": descriptor["contract_version"], "kind": kind}


def target_key(app_id, proposal):
    """Same target cannot be re-registered with another rate, mode or request ID."""
    target = {"app_id": app_id, "subject": proposal["subject"]}
    if app_id in FORECAST_APPS:
        target.update(profile_id=proposal["profile_id"], model_id=proposal["model_id"], target_at=proposal["target_at"])
    else:
        target.update(window_start=proposal["window_start"], window_end=proposal["window_end"])
    return _hash(target)


def ordinary_target_key(envelope):
    """Recognize an ordinary imported target without relaxing its own contract."""
    app_id = envelope.get("app_id")
    if app_id not in FORECAST_APPS | BINARY_APPS:
        return None
    try:
        inputs = envelope["inputs"]
        proposal = {"profile_id": envelope["profile_id"], "subject": envelope["subject"]}
        if app_id in FORECAST_APPS:
            proposal.update(model_id=inputs["model_id"], target_at=_time(inputs["target_at"], "target_at"))
        else:
            proposal.update(window_start=_time(inputs["forecast_window_start"], "window_start"),
                            window_end=_time(inputs["forecast_window_end"], "window_end"))
        return target_key(app_id, proposal)
    except (ValueError, KeyError, TypeError):
        return None


def _references(app_id, proposal, profile, sources, now):
    if not isinstance(profile, dict) or profile.get("id") != proposal["profile_id"] or profile.get("app_id") != app_id:
        _fail("prospective_profile_mismatch", "profile_id", "Select an existing profile for this application.")
    try:
        validate_policy(app_id, profile["policy"])
    except (ValueError, KeyError):
        _fail("prospective_profile_mismatch", "profile_id", "The stored policy does not satisfy the application contract.")
    if _time(profile["created_at"], "profile.created_at") > now:
        _fail("prospective_future_reference", "profile_id", "The profile must exist before prediction registration.")
    for field, kinds in (("forecast_source_id", {"forecast"}),
                         ("observation_source_id", {"observation", "sensor", "report"})):
        source = sources.get(proposal[field])
        if not isinstance(source, dict) or source.get("id") != proposal[field]:
            _fail("prospective_source_missing", field, "Register both evidence channels before prediction registration.")
        if source.get("kind") not in kinds:
            _fail("prospective_source_kind_mismatch", field, "The source kind does not match its declared evidence channel.")
        if source.get("subject") is not None and source["subject"] != proposal["subject"]:
            _fail("prospective_source_subject_mismatch", field, "The source association must cover the selected subject.")
        if _time(source["created_at"], field) > now:
            _fail("prospective_future_reference", field, "The source must exist before prediction registration.")


def build_preview(app_id, proposal, profile, sources, predictions, outcomes, now, checkpoint):
    """Rebuild the eligible model and bind an untouched future target."""
    now = _time(now, "server_time")
    proposal = normalize_proposal(app_id, proposal)
    _references(app_id, proposal, profile, sources, now)
    if app_id in FORECAST_APPS:
        if proposal["target_at"] <= now:
            _fail("prospective_target_not_future", "target_at", "Register a numerical target strictly after the server time.")
    else:
        start = _datetime(proposal["window_start"], "window_start")
        issued = _datetime(now, "server_time")
        lead = start - issued
        lead_microseconds = (lead.days * 86400 + lead.seconds) * 1_000_000 + lead.microseconds
        if start <= issued or lead_microseconds < profile["policy"]["minimum_lead_seconds"] * 1_000_000:
            _fail("prospective_insufficient_lead", "window_start", "Register before the window starts and preserve the policy's minimum lead.")
    identity = group_identity(app_id, proposal, profile)
    group_id = _hash(identity)
    if any(item["group_id"] == group_id and item["data_mode"] != proposal["data_mode"] for item in predictions):
        _fail("prospective_mode_conflict", "data_mode", "This learning group already has a different data mode; use a separate profile or subject.", conflict=True)
    key = target_key(app_id, proposal)
    if any(item["target_key"] == key for item in predictions):
        _fail("prospective_target_exists", "target", "This forecast target already has an immutable registration.", conflict=True)
    with localcontext() as arithmetic:
        arithmetic.prec, arithmetic.rounding = 96, ROUND_HALF_EVEN
        rate, config = _config(proposal["learning_rate"], proposal["min_history"])
        config["availability_rule"] = "max(observed_at, server_received_at) strictly before next server issue time"
        config["training_scope"] = "prior_registered_outcomes_in_same_cohort"
        cohort_id = _hash({"group_id": group_id, "data_mode": proposal["data_mode"], "config": config,
                           "forecast_source_id": proposal["forecast_source_id"],
                           "observation_source_id": proposal["observation_source_id"]})
        by_id = {item["id"]: item for item in predictions if item["cohort_id"] == cohort_id}
        eligible = []
        for outcome in outcomes:
            earlier = by_id.get(outcome["prediction_id"])
            available = max(outcome["observed_at"], outcome["created_at"])
            if earlier is not None and available < now:
                eligible.append({"baseline": Decimal(earlier["baseline"]), "label": Decimal(outcome["observation"]),
                                 "observed": _datetime(available, "available_at"),
                                 "prediction_id": earlier["id"], "outcome_id": outcome["id"],
                                 "outcome_digest": outcome["payload_digest"]})
        eligible.sort(key=lambda row: (row["observed"], row["prediction_id"]))
        history_digest = _hash([{key: value.isoformat() if key == "observed" else str(value) if isinstance(value, Decimal) else value
                                for key, value in row.items()} for row in eligible])
        state = _initial_state(identity["kind"], app_id, rate, history_digest)
        batches = []
        for row in eligible:
            if not batches or row["observed"] != batches[-1][0]["observed"]:
                batches.append([])
            batches[-1].append(row)
        for batch in batches:
            _update(state, batch, rate)
        state_digest = _state_digest(cohort_id, state)
        prediction = predict_from_state({**identity, "id": cohort_id, "state": state, "state_digest": state_digest},
                                        proposal["baseline"])
        prediction["scoring_eligible"] = prediction["trained_on_count"] >= proposal["min_history"]
    preview_digest = _hash({"proposal": proposal, "checkpoint": checkpoint, "state_digest": state_digest})
    return {"prospective_version": VERSION, "app_id": app_id, "proposal": proposal,
            "generated_at": now, "checkpoint": deepcopy(checkpoint), "state_digest": state_digest,
            "preview_digest": preview_digest,
            "group": {**identity, "id": group_id, "cohort_id": cohort_id, "data_mode": proposal["data_mode"]},
            "config": config, "prediction": prediction, "state": state, "target_key": key}


def make_prediction(preview, request, identifier, request_id, actor):
    proposal, group = preview["proposal"], preview["group"]
    return {"id": identifier, "created_at": preview["generated_at"], "actor": actor,
            "request_id": request_id, "payload_digest": _hash(request), "request": deepcopy(request),
            "prospective_version": VERSION, "app_id": preview["app_id"],
            "group_id": group["id"], "cohort_id": group["cohort_id"], "target_key": preview["target_key"],
            **{key: group[key] for key in ("kind", "profile_id", "subject", "model_id", "unit", "contract_version", "data_mode")},
            **{key: proposal[key] for key in ("target_at", "window_start", "window_end") if key in proposal},
            "forecast_source_id": proposal["forecast_source_id"], "observation_source_id": proposal["observation_source_id"],
            "config": deepcopy(preview["config"]), "state": deepcopy(preview["state"]),
            **preview["prediction"], "training_checkpoint": deepcopy(preview["checkpoint"])}


def make_outcome(prediction, payload, profile, now, identifier, request_id, actor):
    value = normalize_outcome(prediction, payload)
    now = _time(now, "server_time")
    if value["source_id"] != prediction["observation_source_id"]:
        _fail("prospective_outcome_source_mismatch", "source_id", "Use the observation channel frozen when this prediction was registered.")
    target = prediction.get("target_at", prediction.get("window_end"))
    if not prediction["created_at"] < target <= value["observed_at"] <= now:
        _fail("prospective_outcome_not_available", "observed_at", "A complete outcome must be available after the target or entire window and no later than server time.")
    if prediction["kind"] == "binary_outcome":
        age = _datetime(now, "server_time") - _datetime(value["observed_at"], "observed_at")
        age_microseconds = (age.days * 86400 + age.seconds) * 1_000_000 + age.microseconds
        if age_microseconds > profile["policy"]["max_observation_age_seconds"] * 1_000_000:
            _fail("prospective_outcome_stale", "observed_at", "The completed outcome exceeds the profile's observation-age allowance.")
    observed = value["observation"] if prediction["kind"] == "numeric_forecast" else str(int(value["observation"]))
    with localcontext() as arithmetic:
        arithmetic.prec, arithmetic.rounding = 96, ROUND_HALF_EVEN
        baseline_loss = abs(Decimal(prediction["baseline"]) - Decimal(observed))
        adaptive_loss = abs(Decimal(prediction["adaptive"]) - Decimal(observed))
        if prediction["kind"] == "binary_outcome":
            baseline_loss, adaptive_loss = baseline_loss ** 2, adaptive_loss ** 2
    request = {"prediction_id": prediction["id"], **value}
    return {"id": identifier, "prediction_id": prediction["id"], "created_at": now, "actor": actor,
            "request_id": request_id, "payload_digest": _hash(request), "request": request,
            "observation": observed, "observed_at": value["observed_at"], "source_id": value["source_id"],
            "baseline_loss": _decimal_text(baseline_loss), "adaptive_loss": _decimal_text(adaptive_loss),
            "scored": prediction["scoring_eligible"]}


def decorate_prediction(prediction, outcome, now):
    item = deepcopy(prediction)
    target = prediction.get("target_at", prediction.get("window_end"))
    item.update(outcome=deepcopy(outcome), status="completed" if outcome is not None else "overdue" if target <= now else "pending",
                scored=outcome["scored"] if outcome is not None else False,
                baseline_loss=outcome["baseline_loss"] if outcome is not None else None,
                adaptive_loss=outcome["adaptive_loss"] if outcome is not None else None)
    return item


def build_report(app_id, predictions, outcomes, now, checkpoint, *, profile_id=None, data_mode=None):
    descriptor = next((entry for entry in learning_catalog() if entry["id"] == app_id), None)
    if descriptor is None:
        _fail("unknown_application", "app_id", "Select a registered application.")
    if profile_id is not None:
        _identifier(profile_id, "profile_id")
    if data_mode is not None and (not isinstance(data_mode, str) or data_mode not in MODES):
        _fail("invalid_data_mode", "data_mode", "Filter by synthetic or field data.")
    now = _time(now, "server_time")
    selected = [p for p in predictions if p["app_id"] == app_id and (profile_id is None or p["profile_id"] == profile_id)
                and (data_mode is None or p["data_mode"] == data_mode)]
    by_prediction = {item["prediction_id"]: item for item in outcomes}
    rows = [decorate_prediction(item, by_prediction.get(item["id"]), now)
            for item in sorted(selected, key=lambda item: (item["created_at"], item["id"]))]
    groups = {}
    counts = {key: 0 for key in COUNTS}
    with localcontext() as arithmetic:
        arithmetic.prec, arithmetic.rounding = 96, ROUND_HALF_EVEN
        for row in rows:
            group = groups.setdefault(row["cohort_id"], {
                "id": row["cohort_id"], **{key: row[key] for key in (
                    "group_id", "kind", "profile_id", "subject", "model_id", "unit", "data_mode", "config")},
                "counts": {key: 0 for key in COUNTS}, "_losses": []})
            keys = ["registered", row["status"]]
            if row["status"] == "completed":
                keys.append("scored" if row["scored"] else "warmup")
                if row["scored"]:
                    group["_losses"].append((Decimal(row["baseline_loss"]), Decimal(row["adaptive_loss"])))
            for key in keys:
                counts[key] += 1
                group["counts"][key] += 1
        for group in groups.values():
            group["metrics"] = _metric_summary(group["kind"], group.pop("_losses"))
    return {"prospective_version": VERSION, "app_id": app_id,
            "eligibility": {key: descriptor[key] for key in ("supported", "kind", "reason")},
            "mode": "prospective_registration", "generated_at": now, "checkpoint": deepcopy(checkpoint),
            "counts": counts, "groups": [groups[key] for key in sorted(groups)], "predictions": rows,
            "filters": {"profile_id": profile_id, "data_mode": data_mode},
            "field_validation": "not_established", "population_coverage": "registered_predictions_only",
            "auto_promoted": False, "limitations": [
                "Registration time comes from the host clock; an independent checkpoint and trusted time source are needed to establish external chronology.",
                "Only earlier registered outcomes in the same declared mode, profile, subject, model, configuration and source channels train each prediction.",
                "Field is an operator declaration, not source authentication. Historical uploads do not seed this prospective learner.",
                "Every registration remains in coverage counts; loss averages use only completed, scoring-eligible outcomes. Missing outcomes never become negative labels.",
                "Coverage concerns registered predictions only. Unregistered opportunities and external population coverage remain unknown.",
                "Overlapping warning windows may be correlated; record counts are not a count of independent samples or evidence of statistical significance.",
                "Numerical target_at is a declared observation endpoint; suitability of averaging periods and the domain's prediction horizon needs independent review.",
                "No learned estimate is promoted to an operational command or a source forecast replacement.",
            ]}


def validate_history(events):
    """Replay each prospective write against its exact earlier ledger prefix.

    The enclosing Store checks hashes and relational projections first. This
    additional pass checks prediction meaning, chronology and actual frozen
    state, so an internally inconsistent model is not accepted just because its
    JSON is correctly hashed. It cannot expose a consistent whole-ledger rewrite.
    """
    profiles, sources, predictions, outcomes = {}, {}, [], []
    prediction_index, completed, reserved, ordinary = {}, set(), set(), set()
    latest = None
    for event in events:
        entity, kind = event["entity"], event["kind"]
        timestamp = _datetime(event["created_at"], "created_at")
        if kind in {"prediction.registered", "prediction.outcome_recorded"}:
            if latest is not None and timestamp < latest:
                _fail("prospective_clock_regressed", "created_at", "A prospective event precedes earlier retained evidence.")
            _identifier(entity["id"], "id")
            _identifier(entity["request_id"], "request_id")
            if entity["actor"] not in {"admin", "operator"}:
                _fail("prospective_actor_mismatch", "actor", "Prospective mutations require an operational role.")
        if kind == "profile.created":
            profiles[entity["id"]] = entity
        elif kind == "source.created":
            sources[entity["id"]] = entity
        elif kind == "record.ingested":
            key = ordinary_target_key(entity)
            if key is not None:
                if key in reserved:
                    _fail("prospective_target_reserved", "target", "An ordinary record conflicts with a prospective target.")
                ordinary.add(key)
        elif kind == "prediction.registered":
            if len(predictions) >= LIMIT:
                _fail("prospective_prediction_limit", "prediction", "The prospective ledger exceeds its prediction limit.")
            request = normalize_proposal(entity["app_id"], entity["request"], registration=True)
            proposal = {key: value for key, value in request.items() if key not in GUARDS}
            checkpoint = {"count": event["seq"] - 1, "head": event["previous_hash"]}
            if {"count": request["expected_count"], "head": request["expected_head"]} != checkpoint:
                _fail("prospective_checkpoint_mismatch", "checkpoint", "The retained registration has an inconsistent ledger checkpoint.")
            preview = build_preview(entity["app_id"], proposal, profiles.get(proposal["profile_id"]), sources,
                                    predictions, outcomes, entity["created_at"], checkpoint)
            if (request["expected_state_digest"] != preview["state_digest"]
                    or request["expected_preview_digest"] != preview["preview_digest"] or preview["target_key"] in ordinary):
                _fail("prospective_state_mismatch", "state", "The retained registration does not match the earlier model and target history.")
            expected = make_prediction(preview, request, entity["id"], entity["request_id"], entity["actor"])
            if _hash(expected) != _hash(entity):
                _fail("prospective_prediction_mismatch", "prediction", "The retained prediction differs from its registered inputs and earlier learning state.")
            predictions.append(entity)
            prediction_index[entity["id"]] = entity
            reserved.add(entity["target_key"])
        elif kind == "prediction.outcome_recorded":
            prediction = prediction_index.get(entity["prediction_id"])
            if prediction is None or prediction["id"] in completed:
                _fail("prospective_outcome_mismatch", "prediction_id", "An outcome must complete exactly one earlier prediction.")
            request = entity["request"]
            if not isinstance(request, dict) or request.get("prediction_id") != prediction["id"]:
                _fail("prospective_outcome_mismatch", "prediction_id", "The outcome request does not identify the retained prediction.")
            payload = {key: value for key, value in request.items() if key != "prediction_id"}
            expected = make_outcome(prediction, payload, profiles[prediction["profile_id"]], entity["created_at"],
                                    entity["id"], entity["request_id"], entity["actor"])
            if _hash(expected) != _hash(entity):
                _fail("prospective_outcome_mismatch", "outcome", "The retained outcome loss differs from the frozen prediction.")
            outcomes.append(entity)
            completed.add(prediction["id"])
        latest = timestamp if latest is None else max(latest, timestamp)
