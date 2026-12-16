"""Versioned, pure reconciliation contracts for the thirty application adapters.

These operators reconcile submitted records with an explicit stored policy and
registered references. They do not generate forecasts, certify source truth, or
implement the canonical operator engine. The frozen root replay is independent.
All arithmetic is bounded decimal arithmetic; no fixture threshold is a default.
"""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import re


CONTRACT_VERSION = "recognition-ops-1"
MAX_ITEMS = 64
MAX_NUMBER = Decimal("1e18")
MAX_SCALE = 12
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")


class ValidationError(ValueError):
    """A safe diagnostic containing field names, never submitted values."""

    def __init__(self, code, field, message):
        self.code = code
        self.field = field
        super().__init__(message)


def _fail(code, field, message):
    raise ValidationError(code, field, message)


def _field(name, label=None, kind="string", *, unit=None, options=None,
           minimum=None, maximum=None, nullable=False, description=""):
    result = {"name": name, "label": label or name.replace("_", " ").capitalize(),
              "type": kind, "required": True, "unit": unit,
              "options": options or [], "description": description}
    if minimum is not None:
        result["minimum"] = minimum
    if maximum is not None:
        result["maximum"] = maximum
    if nullable:
        result["nullable"] = True
    return result


def _number(name, unit=None, minimum=None, label=None):
    return _field(name, label, "number", unit=unit, minimum=minimum)


def _integer(name, unit=None, minimum=0):
    return _field(name, kind="integer", unit=unit, minimum=minimum)


def _unit(options=None):
    return _field("unit", options=options,
                  description="Explicit unit; must equal the stored policy unit.")


_BINARY_INPUTS = [
    _field("prediction", "Warning predicts an event", "boolean"),
    _field("observation", "Observed event", "boolean", nullable=True,
           description="Null while unresolved; missing evidence is not a quiet outcome."),
    _field("forecast_window_start", kind="datetime"),
    _field("forecast_window_end", kind="datetime"),
    _field("warning_issued_at", kind="datetime"),
    _field("observed_at", kind="datetime", nullable=True,
           description="Time the complete window observation became available."),
    _field("observation_complete", kind="boolean"),
]
_BINARY_POLICY = [
    _integer("minimum_lead_seconds", "s"),
    _integer("max_observation_age_seconds", "s"),
]
_BINARY_COMPLETION = ["observation", "observed_at", "observation_complete"]
_FORECAST_TIMES = [
    _field("prediction_issued_at", kind="datetime"),
    _field("target_at", kind="datetime"),
    _field("observed_at", kind="datetime"),
]


def _app(app_id, domain, title, operation, inputs, policy=(), *,
         comparable=(), completion=(), description=None, boundary=None):
    return {"id": app_id, "domain": domain, "title": title,
            "description": description or title + " under the selected policy.",
            "inputs": list(inputs), "policy_fields": list(policy),
            "completion_fields": list(completion),
            "contract_version": CONTRACT_VERSION,
            "boundary": boundary or "A supplied-data reconciliation result; source truth and field performance require independent evidence.",
            "_operation": operation, "_comparable": list(comparable)}


_CATALOG = [
    _app("climate.storm_outcome", "Climate", "Storm warning and observed occurrence", "binary",
         _BINARY_INPUTS, _BINARY_POLICY, completion=_BINARY_COMPLETION),
    _app("climate.model_spread", "Climate", "Temperature model spread", "spread",
         [_number("model_a_value"), _number("model_b_value"), _field("model_a_id"),
          _field("model_b_id"), _field("variable"), _unit(["degC"]),
          _field("target_at", kind="datetime")],
         [_number("max_spread", minimum=0), _field("variable"), _unit(["degC"])],
         comparable=["variable", "unit"]),
    _app("food.cold_chain_excursion", "Food supply", "Cold-chain excursion duration", "excursion",
         [_number("excursion_minutes", "min", 0), _field("temperature_band_id"),
          _unit(["min"]), _field("window_start", kind="datetime"),
          _field("window_end", kind="datetime")],
         [_number("max_duration_minutes", "min", 0), _field("temperature_band_id"),
          _unit(["min"])], comparable=["temperature_band_id", "unit"]),
    _app("food.assay_batch_link", "Food supply", "Assay reference associated with batch", "reference",
         [_field("evidence_id")], boundary="Checks a registered assay's batch association; does not establish food safety or assay accuracy."),
    _app("grid.warning_outcome", "Power grid", "Fault warning and later outage", "binary",
         _BINARY_INPUTS, _BINARY_POLICY, completion=_BINARY_COMPLETION,
         boundary="Reconciles an existing warning with a complete observed window; supplies no fault predictor or automatic grid control."),
    _app("grid.capacity_change", "Power grid", "Comparable battery capacity change", "capacity",
         [_number("baseline_capacity", "Wh", 0), _number("measured_capacity", "Wh", 0),
          _field("baseline_protocol_id"), _field("measurement_protocol_id"),
          _number("baseline_temperature_c", "degC"), _number("measurement_temperature_c", "degC"),
          _field("baseline_at", kind="datetime"), _field("measured_at", kind="datetime"), _unit(["Wh"])],
         [_number("max_loss", "Wh", 0), _number("max_temperature_difference_c", "degC", 0),
          _field("protocol_id"), _unit(["Wh"])], comparable=["unit"],
         boundary="Compares capacity readings from the named protocol and temperature tolerance; not a universal state-of-health estimator."),
    _app("food_security.crop_forecast_error", "Food security", "Crop yield forecast error", "forecast_error",
         [_number("forecast_value", "t", 0), _number("observed_value", "t", 0),
          _field("crop"), _field("season"), _field("model_id"), _unit(["t"]), *_FORECAST_TIMES],
         [_number("max_error", "t", 0), _field("crop"), _field("season"), _unit(["t"])],
         comparable=["crop", "season", "unit"]),
    _app("food_security.inventory_balance", "Food security", "Inventory after deliveries and demand", "balance",
         [_number("opening_stock", minimum=0), _number("incoming_stock", minimum=0),
          _number("demand", minimum=0), _field("commodity"), _unit(),
          _field("window_start", kind="datetime"), _field("window_end", kind="datetime")],
         [_field("commodity"), _unit()], comparable=["commodity", "unit"]),
    _app("health.report_evidence_link", "Healthcare", "Report reference availability", "reference",
         [_field("evidence_id")], boundary="Checks registered reference availability; provides no diagnosis, treatment recommendation or medical-claim validation."),
    _app("health.monitoring_gap", "Healthcare", "Monitoring interval", "monitoring_gap",
         [_field("previous_at", kind="datetime"), _field("current_at", kind="datetime"),
          _field("monitor_id")],
         [_integer("max_gap_seconds", "s"), _field("monitor_id")], comparable=["monitor_id"]),
    _app("ai.claim_source_link", "AI reliability", "Claim reference availability", "reference",
         [_field("evidence_id")], boundary="Checks that the declared source is registered; does not evaluate entailment, authenticity or claim truth."),
    _app("ai.sum_reconciliation", "AI reliability", "Reported sum and exact recomputation", "sum",
         [_number("reported_total"), _field("terms", kind="number_list"),
          _unit(), _field("calculation_id")], [_unit()], comparable=["unit"]),
    _app("water.groundwater_forecast_error", "Water", "Groundwater forecast error", "forecast_error",
         [_number("forecast_value", "cm"), _number("observed_value", "cm"),
          _field("datum"), _field("model_id"), _unit(["cm"]), *_FORECAST_TIMES],
         [_number("max_error", "cm", 0), _field("datum"), _unit(["cm"])], comparable=["datum", "unit"]),
    _app("water.paired_lab_difference", "Water", "Comparable laboratory reading difference", "paired",
         [_number("reading_a", minimum=0), _number("reading_b", minimum=0),
          _field("analyte"), _field("method_a_id"), _field("method_b_id"), _unit()],
         [_number("max_difference", minimum=0), _field("analyte"), _field("method_id"), _unit()],
         comparable=["analyte", "unit"]),
    _app("security.transcript_binding", "Cybersecurity", "Transcript digest and registered fixture", "transcript",
         [_field("transcript_digest"), _field("fixture_id")],
         boundary="Checks digest equality with a registered fixture; does not establish cryptographic security or implement a signature/key-establishment primitive."),
    _app("security.issuer_sequence", "Cybersecurity", "Issuer event sequence", "sequence",
         [_integer("sequence")], [_integer("initial_sequence")]),
    _app("finance.duplicate_transaction_id", "Financial stability", "Repeated transaction identifier", "duplicate",
         [_field("transaction_id")],
         boundary="Finds repeated IDs in retained records for the same subject; not fraud detection or a money-transfer service."),
    _app("finance.stress_forecast_error", "Financial stability", "Stress indicator forecast error", "forecast_error",
         [_number("forecast_value"), _number("observed_value"), _field("indicator_id"),
          _field("scale_id"), _field("model_id"), _unit(), *_FORECAST_TIMES],
         [_number("max_error", minimum=0), _field("indicator_id"), _field("scale_id"), _unit()],
         comparable=["indicator_id", "scale_id", "unit"]),
    _app("disaster.flood_warning_outcome", "Disasters", "Flood warning and gauge event", "binary",
         _BINARY_INPUTS, _BINARY_POLICY, completion=_BINARY_COMPLETION),
    _app("disaster.slope_displacement", "Disasters", "Slope marker displacement", "displacement",
         [_number("baseline_position", "mm"), _number("current_position", "mm"),
          _field("reference_frame"), _unit(["mm"]),
          _field("baseline_at", kind="datetime"), _field("measured_at", kind="datetime")],
         [_number("max_displacement", "mm", 0), _field("reference_frame"), _unit(["mm"])],
         comparable=["reference_frame", "unit"]),
    _app("agriculture.soil_sample_link", "Agriculture", "Registered soil sample and field association", "reference",
         [_field("evidence_id")]),
    _app("agriculture.irrigation_excess", "Agriculture", "Irrigation above scheduled volume", "irrigation",
         [_number("actual_volume", "L", 0), _number("scheduled_volume", "L", 0),
          _field("schedule_id"), _unit(["L"]),
          _field("window_start", kind="datetime"), _field("window_end", kind="datetime")],
         [_number("max_excess", "L", 0), _field("schedule_id"), _unit(["L"])],
         comparable=["schedule_id", "unit"]),
    _app("logistics.delivery_delay", "Logistics", "Arrival delay against retained schedule", "delivery",
         [_field("scheduled_arrival", kind="datetime"),
          _field("actual_arrival", kind="datetime", nullable=True)],
         [_integer("max_delay_seconds", "s")], completion=["actual_arrival"]),
    _app("logistics.custody_sequence", "Logistics", "Custody handoff sequence", "sequence",
         [_integer("sequence")], [_integer("initial_sequence")]),
    _app("research.product_reconciliation", "Reproducibility", "Reported product and exact recomputation", "product",
         [_number("reported_product"), _field("factors", kind="number_list"),
          _unit(), _field("calculation_id")], [_unit()], comparable=["unit"]),
    _app("research.calibration_link", "Reproducibility", "Calibration reference and instrument association", "reference",
         [_field("evidence_id")],
         boundary="Checks a registered calibration's subject association; does not establish validity period, metrological traceability or instrument accuracy."),
    _app("quantum.shot_reconciliation", "Quantum computing", "Shot counts and reported total", "shots",
         [_integer("reported_total", "shot"), _field("counts", kind="integer_list", minimum=0),
          _field("circuit_id"), _field("run_id")], [_field("circuit_id")], comparable=["circuit_id"],
         boundary="Reconciles supplied shot counts; establishes no physical hardware validation or quantum advantage."),
    _app("quantum.error_count_excess", "Quantum computing", "Comparable error count and reference", "errors",
         [_integer("error_count", "count"), _integer("reference_count", "count"),
          _integer("exposure_count", "shot", 1), _integer("reference_exposure_count", "shot", 1),
          _field("protocol_id")],
         [_integer("max_excess", "count"), _field("protocol_id")], comparable=["protocol_id"]),
    _app("environment.air_quality_error", "Environmental monitoring", "Air quality forecast error", "forecast_error",
         [_number("forecast_value", minimum=0), _number("observed_value", minimum=0),
          _field("variable"), _field("model_id"), _unit(),
          _integer("averaging_seconds", "s", 1), *_FORECAST_TIMES],
         [_number("max_error", minimum=0), _field("variable"), _unit(),
          _integer("averaging_seconds", "s", 1)], comparable=["variable", "unit", "averaging_seconds"]),
    _app("environment.emissions_balance", "Environmental monitoring", "Emissions total and component sum", "emissions",
         [_number("reported_total", minimum=0), _field("components", kind="number_list", minimum=0),
          _field("substance"), _unit(), _field("window_start", kind="datetime"),
          _field("window_end", kind="datetime")],
         [_field("substance"), _unit()], comparable=["substance", "unit"]),
]
_BY_ID = {item["id"]: item for item in _CATALOG}
for _index, _descriptor in enumerate(_CATALOG, 1):
    _descriptor["demo_case"] = _index


def catalog():
    """Return independent JSON-safe descriptors without operational defaults."""
    return [{k: deepcopy(v) for k, v in entry.items() if not k.startswith("_")}
            for entry in _CATALOG]


def _definition(app_id):
    if not isinstance(app_id, str) or app_id not in _BY_ID:
        _fail("unknown_application", "app_id", "Select a registered application contract.")
    return _BY_ID[app_id]


def _decimal(value, field):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        _fail("invalid_number", field, "Use a finite decimal number or decimal string.")
    raw = str(value)
    if len(raw) > 80 or not _NUMBER.fullmatch(raw):
        _fail("invalid_number", field, "Use a finite decimal number or decimal string.")
    try:
        number = Decimal(raw)
    except InvalidOperation:
        _fail("invalid_number", field, "Use a finite decimal number or decimal string.")
    if not number.is_finite() or number.copy_abs() > MAX_NUMBER or number.as_tuple().exponent < -MAX_SCALE:
        _fail("number_out_of_range", field, "Numbers allow magnitude at most 1e18 and at most twelve decimal places.")
    return number


def _decimal_text(number):
    if not number:
        return "0"
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _timestamp(value, field):
    if not isinstance(value, str) or not 20 <= len(value) <= 40:
        _fail("invalid_timestamp", field, "Use an ISO 8601 timestamp with an explicit UTC offset.")
    # Require a time and explicit offset; datetime.fromisoformat accepts other forms.
    if len(value) < 11 or value[10] != "T":
        _fail("invalid_timestamp", field, "Use an ISO 8601 timestamp with an explicit UTC offset.")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError
        return result.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        _fail("invalid_timestamp", field, "Use an ISO 8601 timestamp with an explicit UTC offset.")


def _time_text(value):
    return value.isoformat().replace("+00:00", "Z")


def _seconds(delta):
    return Decimal(delta.days * 86400 + delta.seconds) + Decimal(delta.microseconds) / Decimal(1000000)


def _string(value, field):
    if (not isinstance(value, str) or not value or len(value) > 120
            or value != value.strip() or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        _fail("invalid_string", field, "Use a nonempty string of at most 120 characters without control characters or surrounding spaces.")
    return value


def _identifier(value, field):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        _fail("invalid_identifier", field, "Use an identifier of at most 120 ASCII letters, digits, periods, colons, hyphens or underscores.")
    return value


def _parse_field(value, descriptor, field):
    if value is None:
        if descriptor.get("nullable"):
            return None
        _fail("null_not_allowed", field, "This field cannot be null.")
    kind = descriptor["type"]
    if kind == "number":
        result = _decimal(value, field)
    elif kind == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            _fail("invalid_integer", field, "Use a JSON integer, not a boolean or numeric string.")
        result = value
        if abs(result) > 10**18:
            _fail("number_out_of_range", field, "Integer magnitude must not exceed 1e18.")
    elif kind == "boolean":
        if not isinstance(value, bool):
            _fail("invalid_boolean", field, "Use a JSON boolean.")
        result = value
    elif kind == "datetime":
        result = _timestamp(value, field)
    elif kind in ("number_list", "integer_list"):
        if not isinstance(value, list) or not 1 <= len(value) <= MAX_ITEMS:
            _fail("invalid_list", field, "Use a nonempty list containing at most 64 values.")
        item_descriptor = {**descriptor, "type": "number" if kind == "number_list" else "integer"}
        return [_parse_field(item, item_descriptor, field) for item in value]
    else:
        result = _string(value, field)
    if descriptor.get("options") and result not in descriptor["options"]:
        _fail("invalid_option", field, "Select one of the declared options.")
    if descriptor.get("minimum") is not None and result < descriptor["minimum"]:
        _fail("below_minimum", field, "Value is below the declared minimum.")
    if descriptor.get("maximum") is not None and result > descriptor["maximum"]:
        _fail("above_maximum", field, "Value is above the declared maximum.")
    return result


def _parse_object(value, descriptors, field, *, allow_missing=False):
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        _fail("invalid_object", field, "Use an object with named fields.")
    allowed = {descriptor["name"] for descriptor in descriptors}
    if value.keys() - allowed:
        _fail("unexpected_field", field, "The object contains a field outside the contract.")
    missing = sorted(allowed - value.keys())
    if missing and not allow_missing:
        _fail("missing_field", field, "Supply every field required by the stored policy contract.")
    parsed = {descriptor["name"]: _parse_field(value[descriptor["name"]], descriptor,
                                              field + "." + descriptor["name"])
              for descriptor in descriptors if descriptor["name"] in value}
    return parsed, missing


def _json_values(value):
    if isinstance(value, Decimal):
        return _decimal_text(value)
    if isinstance(value, datetime):
        return _time_text(value)
    if isinstance(value, dict):
        return {key: _json_values(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_values(item) for item in value]
    return value


def validate_policy(app_id, policy):
    """Reject absent/extra policy fields and return canonical JSON-safe values."""
    descriptor = _definition(app_id)
    parsed, _ = _parse_object(policy, descriptor["policy_fields"], "policy")
    return _json_values(parsed)


def _result(status, reason, **metrics):
    return {"contract_version": CONTRACT_VERSION, "status": status,
            "reason_codes": [reason], "metrics": _json_values(metrics)}


def _decision(review, reason, **metrics):
    return _result("needs_review" if review else "accepted",
                   reason if review else "within_policy", **metrics)


def _history(envelope, context):
    records = context.get("previous_records", [])
    if not isinstance(records, list):
        _fail("invalid_context", "context.previous_records", "Trusted history must be an ordered record list.")
    return [record for record in records if isinstance(record, dict)
            and record.get("app_id") == envelope["app_id"]
            and record.get("subject") == envelope["subject"]]


def _superseded(envelope, descriptor, history):
    previous_id = envelope.get("supersedes")
    if previous_id is None:
        return None
    _identifier(previous_id, "supersedes")
    candidates = [item for item in history if item.get("id") == previous_id]
    if len(candidates) != 1:
        _fail("invalid_supersedes", "supersedes", "The referenced pending record is not present in trusted history.")
    previous = candidates[0]
    if (not descriptor["completion_fields"] or previous.get("profile_id") != envelope["profile_id"]
            or previous.get("result", {}).get("status") != "insufficient_evidence"):
        _fail("invalid_supersedes", "supersedes", "Only a pending record under the same contract and profile can be completed.")
    frozen = set(previous.get("inputs", {})) | set(envelope["inputs"])
    frozen -= set(descriptor["completion_fields"])
    if any(previous.get("inputs", {}).get(key) != envelope["inputs"].get(key) for key in frozen):
        _fail("changed_forecast", "inputs", "Completion must preserve all original non-observation fields.")
    if not set(previous.get("sources", [])).issubset(envelope["sources"]):
        _fail("changed_sources", "sources", "Completion must retain every original source reference.")
    if _timestamp(envelope["occurred_at"], "occurred_at") < _timestamp(previous["occurred_at"], "context.previous_records.occurred_at"):
        _fail("reversed_completion", "occurred_at", "Completion cannot precede the retained record.")
    return previous


def _registered(envelope, context, now):
    registry = context.get("sources")
    if not isinstance(registry, dict):
        _fail("invalid_context", "context.sources", "Trusted source registry is required.")
    for source_id in envelope["sources"]:
        source = registry.get(source_id)
        if not isinstance(source, dict) or source.get("id") != source_id:
            return _result("insufficient_evidence", "source_unregistered")
        if source.get("subject") is not None and source["subject"] != envelope["subject"]:
            return _result("insufficient_evidence", "source_subject_mismatch")
        if source.get("created_at") is not None and _timestamp(source["created_at"], "context.sources.created_at") > now:
            _fail("invalid_context", "context.sources.created_at", "Registered source cannot have a future creation time.")
    return None


def _check_observed_time(value, occurred, now, field):
    if value > now or value > occurred:
        _fail("future_evidence", "inputs." + field, "Evidence cannot be later than the record event or evaluation time.")


def _binary_window_history(inputs, history, previous):
    start, end = inputs["forecast_window_start"], inputs["forecast_window_end"]
    if start >= end:
        _fail("invalid_window", "inputs.forecast_window_end", "Forecast window end must follow its start.")
    same_window = []
    for record in history:
        recorded_inputs = record.get("inputs", {})
        if not all(key in recorded_inputs for key in ("forecast_window_start", "forecast_window_end")):
            continue
        recorded_start = _timestamp(recorded_inputs["forecast_window_start"], "context.previous_records.inputs.forecast_window_start")
        recorded_end = _timestamp(recorded_inputs["forecast_window_end"], "context.previous_records.inputs.forecast_window_end")
        if recorded_start == start and recorded_end == end:
            same_window.append(record)
    if same_window and previous is None:
        _fail("duplicate_forecast_window", "inputs.forecast_window_start", "This subject already has a retained forecast for this window; complete its pending record explicitly.")
    if previous is not None:
        # Store serializes writes and enforces this too; the pure contract also
        # refuses a new completion when trusted history already contains a child.
        if any(record.get("supersedes") == previous.get("id") for record in history):
            _fail("already_completed", "supersedes", "The referenced record already has a retained completion.")


def _binary(inputs, policy, history, previous, now, occurred):
    start, end, issued = (inputs[key] for key in
                          ("forecast_window_start", "forecast_window_end", "warning_issued_at"))
    _check_observed_time(issued, occurred, now, "warning_issued_at")
    lead = _seconds(start - issued)
    if lead < policy["minimum_lead_seconds"]:
        _fail("insufficient_lead", "inputs.warning_issued_at", "Warning issue time must precede the window by the stored minimum lead.")
    # Ingest supplies server time inside the transaction, so a newly retained
    # pending forecast can be classified before its observation arrives.
    mode = "prospectively_registered" if previous is None and now <= start else "retrospective"
    origin = previous
    seen = set()
    by_id = {item.get("id"): item for item in history}
    while origin and origin.get("supersedes"):
        if origin.get("id") in seen:
            _fail("invalid_context", "context.previous_records", "Trusted completion history contains a cycle.")
        seen.add(origin.get("id"))
        origin = by_id.get(origin["supersedes"])
    if origin and origin.get("received_at"):
        if _timestamp(origin["received_at"], "context.previous_records.received_at") <= start:
            mode = "prospectively_registered"
    metrics = {"outcome": "pending", "evaluation_mode": mode, "lead_seconds": lead,
               "forecast_window_start": start, "forecast_window_end": end}
    observed = inputs["observed_at"]
    if observed is not None:
        _check_observed_time(observed, occurred, now, "observed_at")
        if observed < start:
            _fail("observation_outside_window", "inputs.observed_at", "Observation availability cannot precede the forecast window.")
    if inputs["observation_complete"]:
        if inputs["observation"] is None or observed is None:
            return _result("insufficient_evidence", "outcome_missing", **metrics)
        if observed < end:
            _fail("incomplete_window", "inputs.observed_at", "A complete outcome must cover the entire forecast window.")
    else:
        return _result("insufficient_evidence", "observation_pending", **metrics)
    if now < end:
        return _result("insufficient_evidence", "forecast_window_open", **metrics)
    age = _seconds(now - observed)
    if age > policy["max_observation_age_seconds"]:
        return _result("insufficient_evidence", "observation_stale", observation_age_seconds=age, **metrics)
    outcome = {(True, True): "hit", (False, True): "missed_warning",
               (True, False): "false_warning", (False, False): "correct_quiet"}[
                   (inputs["prediction"], inputs["observation"])]
    metrics.update(outcome=outcome, observation_age_seconds=age)
    review = inputs["prediction"] != inputs["observation"]
    return _result("needs_review" if review else "accepted", outcome, **metrics)


def _reference(inputs, envelope, registry):
    evidence_id = inputs["evidence_id"]
    source = registry.get(evidence_id)
    if evidence_id not in envelope["sources"]:
        return _result("insufficient_evidence", "reference_not_declared", reference_present=False)
    if not isinstance(source, dict):
        return _result("insufficient_evidence", "reference_unregistered", reference_present=False)
    requirements = {
        "food.assay_batch_link": ({"assay"}, True),
        "health.report_evidence_link": ({"report"}, False),
        "ai.claim_source_link": (None, False),
        "agriculture.soil_sample_link": ({"assay", "registry"}, True),
        "research.calibration_link": ({"calibration"}, True),
    }
    kinds, needs_subject = requirements[envelope["app_id"]]
    if kinds is not None and source.get("kind") not in kinds:
        return _result("insufficient_evidence", "reference_kind_mismatch", reference_present=True)
    if needs_subject and source.get("subject") != envelope["subject"]:
        return _result("insufficient_evidence", "reference_subject_unbound", reference_present=True)
    return _result("accepted", "registered_reference_present", reference_present=True)


def evaluate(envelope, profile, context):
    """Evaluate one envelope against a stored profile and a trusted state snapshot.

    Malformed requests raise ValidationError. Missing or incomparable evidence
    yields insufficient_evidence. A valid discrepancy yields needs_review.
    Neither this function nor catalog() mutates arguments or reads wall-clock time.
    """
    if not isinstance(envelope, dict):
        _fail("invalid_object", "record", "Use a record object.")
    required = {"app_id", "profile_id", "subject", "occurred_at", "sources", "inputs"}
    if required - envelope.keys() or envelope.keys() - required - {"supersedes"}:
        _fail("invalid_envelope", "record", "Supply the exact record envelope fields.")
    descriptor = _definition(envelope["app_id"])
    for field in ("profile_id", "subject"):
        _identifier(envelope[field], field)
    if (not isinstance(profile, dict) or profile.get("id") != envelope["profile_id"]
            or profile.get("app_id") != envelope["app_id"]):
        _fail("profile_mismatch", "profile_id", "The stored profile must belong to this application.")
    policy, _ = _parse_object(profile.get("policy"), descriptor["policy_fields"], "policy")
    inputs, missing = _parse_object(envelope["inputs"], descriptor["inputs"], "inputs", allow_missing=True)
    if not isinstance(context, dict) or "now" not in context:
        _fail("invalid_context", "context", "A trusted evaluation timestamp is required.")
    now = _timestamp(context["now"], "context.now")
    occurred = _timestamp(envelope["occurred_at"], "occurred_at")
    if occurred > now:
        _fail("future_record", "occurred_at", "Record event cannot be in the future.")
    source_ids = envelope["sources"]
    if not isinstance(source_ids, list) or not 1 <= len(source_ids) <= 32:
        _fail("invalid_sources", "sources", "Declare between one and 32 registered source IDs.")
    for source_id in source_ids:
        _identifier(source_id, "sources")
    if len(set(source_ids)) != len(source_ids):
        _fail("duplicate_source", "sources", "Declare each source ID only once.")
    history = _history(envelope, context)
    previous = _superseded(envelope, descriptor, history)
    operation = descriptor["_operation"]
    if operation == "binary" and all(key in inputs for key in ("forecast_window_start", "forecast_window_end")):
        _binary_window_history(inputs, history, previous)
    prospective_times = {"forecast_window_start", "forecast_window_end", "scheduled_arrival", "target_at"}
    for key, value in inputs.items():
        if isinstance(value, datetime) and key not in prospective_times:
            _check_observed_time(value, occurred, now, key)
    binary_result = None
    if operation == "binary" and not missing:
        binary_result = _binary(inputs, policy, history, previous, now, occurred)
    unavailable = _registered(envelope, context, now)
    if unavailable:
        return unavailable
    if missing:
        return _result("insufficient_evidence", "inputs_missing", missing_fields=missing)
    incompatible = [key for key in descriptor["_comparable"] if inputs[key] != policy[key]]
    if incompatible:
        return _result("insufficient_evidence", "policy_metadata_mismatch", mismatched_fields=incompatible)
    # 4096 digits exceed the maximum 64-factor bounded product precision.
    with localcontext() as arithmetic:
        arithmetic.prec = 4096
        if operation == "binary":
            return binary_result
        if "window_start" in inputs:
            if inputs["window_start"] >= inputs["window_end"]:
                _fail("invalid_window", "inputs.window_end", "Window end must follow its start.")
            _check_observed_time(inputs["window_end"], occurred, now, "window_end")
        if "baseline_at" in inputs:
            if inputs["baseline_at"] > inputs["measured_at"]:
                _fail("reversed_timestamps", "inputs.measured_at", "Measurement cannot precede its baseline.")
            _check_observed_time(inputs["measured_at"], occurred, now, "measured_at")
        if operation == "forecast_error":
            issued, target, observed = (inputs[key] for key in ("prediction_issued_at", "target_at", "observed_at"))
            if issued > target or target > observed:
                _fail("forecast_time_leakage", "inputs.prediction_issued_at", "Forecast must be issued by its target and observed no earlier than the target.")
            _check_observed_time(observed, occurred, now, "observed_at")
            error = abs(inputs["forecast_value"] - inputs["observed_value"])
            return _decision(error > policy["max_error"], "forecast_error_exceeds_policy",
                             absolute_error=error, limit=policy["max_error"], unit=inputs["unit"],
                             evaluation_mode="retrospective")
        if operation == "spread":
            if inputs["model_a_id"] == inputs["model_b_id"]:
                return _result("insufficient_evidence", "models_not_distinct")
            spread = abs(inputs["model_a_value"] - inputs["model_b_value"])
            return _decision(spread > policy["max_spread"], "model_spread_exceeds_policy",
                             spread=spread, limit=policy["max_spread"], unit=inputs["unit"])
        if operation == "excursion":
            duration = inputs["excursion_minutes"]
            if duration * 60 > _seconds(inputs["window_end"] - inputs["window_start"]):
                _fail("duration_exceeds_window", "inputs.excursion_minutes", "Excursion duration cannot exceed the observation window.")
            return _decision(duration > policy["max_duration_minutes"], "excursion_exceeds_policy",
                             excursion_minutes=duration, excess_minutes=max(Decimal(0), duration - policy["max_duration_minutes"]))
        if operation == "reference":
            return _reference(inputs, envelope, context["sources"])
        if operation == "capacity":
            if any(inputs[key] != policy["protocol_id"] for key in ("baseline_protocol_id", "measurement_protocol_id")):
                return _result("insufficient_evidence", "capacity_protocol_mismatch")
            temperature_gap = abs(inputs["baseline_temperature_c"] - inputs["measurement_temperature_c"])
            if temperature_gap > policy["max_temperature_difference_c"]:
                return _result("insufficient_evidence", "capacity_temperature_mismatch", temperature_difference_c=temperature_gap)
            loss = inputs["baseline_capacity"] - inputs["measured_capacity"]
            return _decision(loss > policy["max_loss"], "capacity_loss_exceeds_policy", capacity_loss=loss,
                             limit=policy["max_loss"], unit=inputs["unit"], temperature_difference_c=temperature_gap)
        if operation == "balance":
            remaining = inputs["opening_stock"] + inputs["incoming_stock"] - inputs["demand"]
            return _decision(remaining < 0, "inventory_shortfall", remaining_stock=remaining, unit=inputs["unit"])
        if operation == "monitoring_gap":
            if inputs["previous_at"] > inputs["current_at"]:
                _fail("reversed_timestamps", "inputs.current_at", "Current reading cannot precede its previous reading.")
            _check_observed_time(inputs["current_at"], occurred, now, "current_at")
            gap = _seconds(inputs["current_at"] - inputs["previous_at"])
            return _decision(gap > policy["max_gap_seconds"], "monitoring_gap_exceeds_policy", gap_seconds=gap)
        if operation in ("sum", "emissions", "product", "shots"):
            if operation == "product":
                total = Decimal(1)
                for factor in inputs["factors"]:
                    total *= factor
                reported = inputs["reported_product"]
            else:
                key = {"sum": "terms", "emissions": "components", "shots": "counts"}[operation]
                total = sum(inputs[key], 0 if operation == "shots" else Decimal(0))
                reported = inputs["reported_total"]
            return _decision(reported != total, "reconciliation_mismatch", computed_total=total,
                             reported_total=reported, difference=reported - total,
                             unit="shot" if operation == "shots" else inputs["unit"])
        if operation == "paired":
            if any(inputs[key] != policy["method_id"] for key in ("method_a_id", "method_b_id")):
                return _result("insufficient_evidence", "laboratory_method_mismatch")
            difference = abs(inputs["reading_a"] - inputs["reading_b"])
            return _decision(difference > policy["max_difference"], "paired_difference_exceeds_policy",
                             absolute_difference=difference, limit=policy["max_difference"], unit=inputs["unit"])
        if operation == "transcript":
            if not _DIGEST.fullmatch(inputs["transcript_digest"]):
                _fail("invalid_digest", "inputs.transcript_digest", "Use a lowercase SHA-256 hexadecimal digest.")
            source = context["sources"].get(inputs["fixture_id"], {})
            if inputs["fixture_id"] not in envelope["sources"] or source.get("kind") not in {"fixture", "manifest"}:
                return _result("insufficient_evidence", "fixture_reference_unavailable")
            digest = source.get("digest")
            if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
                return _result("insufficient_evidence", "fixture_digest_missing")
            return _decision(inputs["transcript_digest"] != digest, "transcript_digest_mismatch",
                             digest_matches=inputs["transcript_digest"] == digest)
        if operation == "sequence":
            accepted = [record for record in history if record.get("result", {}).get("status") == "accepted"]
            expected = policy["initial_sequence"]
            if accepted:
                latest = accepted[-1]
                value = latest.get("inputs", {}).get("sequence")
                if isinstance(value, bool) or not isinstance(value, int):
                    _fail("invalid_context", "context.previous_records", "Accepted sequence history is malformed.")
                expected = value + 1
                if occurred < _timestamp(latest["occurred_at"], "context.previous_records.occurred_at"):
                    _fail("reversed_sequence_time", "occurred_at", "A new sequence event cannot predate the latest accepted event.")
            return _decision(inputs["sequence"] != expected, "sequence_mismatch", expected_sequence=expected,
                             submitted_sequence=inputs["sequence"])
        if operation == "duplicate":
            matches = [record for record in history
                       if record.get("result", {}).get("status") in {"accepted", "needs_review"}
                       and record.get("inputs", {}).get("transaction_id") == inputs["transaction_id"]]
            return _decision(bool(matches), "transaction_id_repeated", previous_occurrences=len(matches))
        if operation == "displacement":
            movement = abs(inputs["current_position"] - inputs["baseline_position"])
            return _decision(movement > policy["max_displacement"], "displacement_exceeds_policy",
                             displacement=movement, limit=policy["max_displacement"], unit=inputs["unit"])
        if operation == "irrigation":
            excess = max(Decimal(0), inputs["actual_volume"] - inputs["scheduled_volume"])
            return _decision(excess > policy["max_excess"], "irrigation_exceeds_policy", excess_volume=excess, unit=inputs["unit"])
        if operation == "delivery":
            arrival = inputs["actual_arrival"]
            if arrival is None:
                return _result("insufficient_evidence", "arrival_pending")
            _check_observed_time(arrival, occurred, now, "actual_arrival")
            delay = max(Decimal(0), _seconds(arrival - inputs["scheduled_arrival"]))
            return _decision(delay > policy["max_delay_seconds"], "delivery_delay_exceeds_policy", delay_seconds=delay)
        if operation == "errors":
            if (inputs["error_count"] > inputs["exposure_count"]
                    or inputs["reference_count"] > inputs["reference_exposure_count"]):
                _fail("errors_exceed_exposure", "inputs.error_count", "Error counts cannot exceed their corresponding exposure counts.")
            if inputs["exposure_count"] != inputs["reference_exposure_count"]:
                return _result("insufficient_evidence", "exposure_mismatch")
            excess = max(0, inputs["error_count"] - inputs["reference_count"])
            return _decision(excess > policy["max_excess"], "error_count_exceeds_policy", excess_count=excess)
    raise RuntimeError("Unimplemented registered contract")
