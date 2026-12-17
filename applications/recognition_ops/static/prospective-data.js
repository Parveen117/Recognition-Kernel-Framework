"use strict";

((root) => {
  const VERSION = "recognition-prospective-1";
  const ID = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$/;
  const DIGEST = /^[a-f0-9]{64}$/;
  const DECIMAL = /^-?(?:0|[1-9]\d*)(?:\.\d+)?$/;
  const NUMERIC = new Set(["food_security.crop_forecast_error", "water.groundwater_forecast_error", "finance.stress_forecast_error", "environment.air_quality_error"]);
  const BINARY = new Set(["climate.storm_outcome", "grid.warning_outcome", "disaster.flood_warning_outcome"]);
  const COMPARISONS = Object.freeze({improved: "Lower adaptive error", worse: "Higher adaptive error", equal: "Equal error", insufficient_data: "More completed outcomes needed"});
  const COUNT_LABELS = Object.freeze({registered: "Registered forecasts", pending: "Awaiting outcomes", overdue: "Past target, awaiting outcome", completed: "Completed outcomes", scored: "Scored outcomes", warmup: "Warm-up outcomes"});

  function fail() { throw new Error("The registered-forecast response is incomplete or inconsistent. Refresh the report."); }
  function kindFor(appId) { return NUMERIC.has(appId) ? "numeric_forecast" : BINARY.has(appId) ? "binary_outcome" : "deterministic"; }
  function identifier(value) { if (typeof value !== "string" || !ID.test(value)) fail(); return value; }
  function digest(value) { if (typeof value !== "string" || !DIGEST.test(value)) fail(); return value; }
  function count(value) {
    if (Number.isSafeInteger(value) && value >= 0) return BigInt(value);
    if (typeof value === "string" && /^(0|[1-9]\d*)$/.test(value) && value.length <= 40) return BigInt(value);
    fail();
  }
  function decimal(value, nullable = false) {
    if (nullable && value === null) return value;
    if (typeof value !== "string" || value.length > 256 || !DECIMAL.test(value)) fail();
    return value;
  }
  function compare(a, b) {
    decimal(a); decimal(b);
    const [x, xf = ""] = a.split("."), [y, yf = ""] = b.split(".");
    const places = Math.max(xf.length, yf.length);
    const left = BigInt(x + xf) * 10n ** BigInt(places - xf.length);
    const right = BigInt(y + yf) * 10n ** BigInt(places - yf.length);
    return left < right ? -1 : left > right ? 1 : 0;
  }
  function timestamp(value) {
    if (typeof value !== "string" || value.length > 48 || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)$/.test(value) || !Number.isFinite(Date.parse(value))) fail();
    return value;
  }
  function timeValue(value) {
    timestamp(value);
    const match = /^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-]\d\d:\d\d)$/.exec(value);
    return BigInt(Date.parse(match[1] + match[3])) * 1000000n + BigInt((match[2] || "").padEnd(9, "0"));
  }
  function checkpoint(value) { if (!value || typeof value !== "object") fail(); count(value.count); digest(value.head); return value; }
  function configuration(value) {
    if (!value || typeof value !== "object") fail();
    decimal(value.learning_rate);
    if (compare(value.learning_rate, "0") <= 0 || compare(value.learning_rate, "1") > 0 || !Number.isSafeInteger(value.min_history) || value.min_history < 0 || value.min_history > 1000) fail();
    return value;
  }
  function sameConfig(a, b) { configuration(a); configuration(b); return compare(a.learning_rate, b.learning_rate) === 0 && a.min_history === b.min_history; }
  function outcomeInput(kind, raw) {
    if (kind === "binary_outcome") {
      if (raw !== "true" && raw !== "false") throw new Error("Choose whether an event occurred in the completed window.");
      return raw === "true";
    }
    if (kind !== "numeric_forecast") throw new Error("This application has no prospective forecast target.");
    const value = typeof raw === "string" ? raw.trim() : "";
    if (!value || value.length > 80 || !DECIMAL.test(value) || (value.split(".")[1] || "").length > 12 || compare(value, "-1000000000000000000") < 0 || compare(value, "1000000000000000000") > 0) throw new Error("Enter a decimal observation with at most twelve decimal places and magnitude at most 1e18.");
    return value;
  }
  function sameProposal(left, right, kind) {
    const fields = ["profile_id", "subject", "data_mode", "forecast_source_id", "observation_source_id"];
    if (kind === "numeric_forecast") fields.push("model_id");
    for (const field of fields) if (left[field] !== right[field]) return false;
    const times = kind === "numeric_forecast" ? ["target_at"] : ["window_start", "window_end"];
    for (const field of times) if (timeValue(left[field]) !== timeValue(right[field])) return false;
    if (kind === "binary_outcome" ? left.baseline !== right.baseline : compare(left.baseline, right.baseline) !== 0) return false;
    return sameConfig(left, right);
  }
  function validProposal(value, kind) {
    if (!value || typeof value !== "object" || kind === "deterministic") fail();
    const allowed = ["profile_id", "subject", "data_mode", "learning_rate", "min_history", "baseline", "forecast_source_id", "observation_source_id", ...(kind === "numeric_forecast" ? ["model_id", "target_at"] : ["window_start", "window_end"])];
    if (Object.keys(value).some((key) => !allowed.includes(key)) || allowed.some((key) => !Object.hasOwn(value, key))) fail();
    for (const field of ["profile_id", "subject", "forecast_source_id", "observation_source_id"]) identifier(value[field]);
    if (!["synthetic", "field"].includes(value.data_mode)) fail();
    configuration(value);
    if (kind === "numeric_forecast") { identifier(value.model_id); decimal(value.baseline); timestamp(value.target_at); }
    else {
      if (typeof value.baseline !== "boolean") fail();
      timestamp(value.window_start); timestamp(value.window_end);
      if (timeValue(value.window_start) >= timeValue(value.window_end)) fail();
    }
    return value;
  }
  function presentPreview(response, appId, request) {
    const kind = kindFor(appId);
    if (!response || response.prospective_version !== VERSION || response.app_id !== appId || kind === "deterministic") fail();
    timestamp(response.generated_at); checkpoint(response.checkpoint); digest(response.state_digest); digest(response.preview_digest);
    validProposal(response.proposal, kind); validProposal(request, kind);
    if (!sameProposal(response.proposal, request, kind)) fail();
    configuration(response.config);
    if (!sameConfig(response.config, request)) fail();
    const group = response.group, prediction = response.prediction;
    if (!group || group.kind !== kind || !prediction || prediction.kind !== kind || prediction.state_digest !== response.state_digest || typeof prediction.scoring_eligible !== "boolean") fail();
    digest(group.id); digest(group.cohort_id);
    for (const field of ["profile_id", "subject", "data_mode"]) if (group[field] !== request[field]) fail();
    if (kind === "numeric_forecast" && group.model_id !== request.model_id) fail();
    decimal(prediction.baseline); decimal(prediction.adaptive); count(prediction.trained_on_count);
    if (prediction.scoring_eligible !== (count(prediction.trained_on_count) >= BigInt(response.config.min_history))) fail();
    const expected = typeof request.baseline === "boolean" ? request.baseline ? "1" : "0" : request.baseline;
    if (compare(prediction.baseline, expected) !== 0 || (kind === "binary_outcome" && (compare(prediction.adaptive, "0") < 0 || compare(prediction.adaptive, "1") > 0))) fail();
    return response;
  }
  function registrationBody(preview) {
    checkpoint(preview.checkpoint); digest(preview.state_digest); digest(preview.preview_digest);
    validProposal(preview.proposal, kindFor(preview.app_id));
    const body = {...preview.proposal, expected_head: preview.checkpoint.head, expected_state_digest: preview.state_digest, expected_preview_digest: preview.preview_digest};
    return JSON.stringify(body).slice(0, -1) + ',"expected_count":' + count(preview.checkpoint.count).toString() + "}";
  }
  function checkedOutcome(outcome, prediction) {
    if (!outcome || typeof outcome !== "object" || outcome.prediction_id !== prediction.id || outcome.source_id !== prediction.observation_source_id || typeof outcome.scored !== "boolean") fail();
    identifier(outcome.id); identifier(outcome.source_id);
    timestamp(outcome.created_at); timestamp(outcome.observed_at); decimal(outcome.observation);
    decimal(outcome.baseline_loss); decimal(outcome.adaptive_loss);
    if (compare(outcome.baseline_loss, "0") < 0 || compare(outcome.adaptive_loss, "0") < 0 || outcome.scored !== prediction.scoring_eligible) fail();
    if (prediction.kind === "binary_outcome" && (!["0", "1"].includes(outcome.observation) || compare(outcome.baseline_loss, "1") > 0 || compare(outcome.adaptive_loss, "1") > 0)) fail();
    const target = prediction.kind === "numeric_forecast" ? prediction.target_at : prediction.window_end;
    if (timeValue(outcome.observed_at) < timeValue(target) || timeValue(outcome.created_at) < timeValue(outcome.observed_at)) fail();
    return outcome;
  }
  function presentPrediction(prediction, appId) {
    const kind = kindFor(appId);
    if (!prediction || prediction.app_id !== appId || prediction.kind !== kind || kind === "deterministic" || !["pending", "overdue", "completed"].includes(prediction.status) || typeof prediction.scored !== "boolean" || typeof prediction.scoring_eligible !== "boolean") fail();
    for (const field of ["id", "profile_id", "subject", "forecast_source_id", "observation_source_id"]) identifier(prediction[field]);
    for (const field of ["group_id", "cohort_id", "state_digest"]) digest(prediction[field]);
    timestamp(prediction.created_at); checkpoint(prediction.training_checkpoint); configuration(prediction.config);
    count(prediction.trained_on_count); decimal(prediction.baseline); decimal(prediction.adaptive);
    if (prediction.scoring_eligible !== (count(prediction.trained_on_count) >= BigInt(prediction.config.min_history))) fail();
    if (!["synthetic", "field"].includes(prediction.data_mode)) fail();
    if (kind === "numeric_forecast") { identifier(prediction.model_id); timestamp(prediction.target_at); if (timeValue(prediction.created_at) >= timeValue(prediction.target_at)) fail(); }
    else {
      timestamp(prediction.window_start); timestamp(prediction.window_end);
      if (timeValue(prediction.created_at) >= timeValue(prediction.window_start) || timeValue(prediction.window_start) >= timeValue(prediction.window_end) || !["0", "1"].includes(prediction.baseline) || compare(prediction.adaptive, "0") < 0 || compare(prediction.adaptive, "1") > 0) fail();
    }
    if (prediction.status === "completed") {
      const outcome = checkedOutcome(prediction.outcome, prediction);
      if (prediction.scored !== outcome.scored || prediction.baseline_loss !== outcome.baseline_loss || prediction.adaptive_loss !== outcome.adaptive_loss) fail();
    } else if (prediction.outcome !== null || prediction.scored || prediction.baseline_loss !== null || prediction.adaptive_loss !== null) fail();
    return prediction;
  }
  function checkedCounts(value) {
    if (!value || typeof value !== "object") fail();
    for (const key of Object.keys(COUNT_LABELS)) count(value[key]);
    if (count(value.registered) !== count(value.pending) + count(value.overdue) + count(value.completed) || count(value.completed) !== count(value.scored) + count(value.warmup)) fail();
    return value;
  }
  function checkedMetrics(value, kind, scored) {
    if (!value || value.primary !== (kind === "numeric_forecast" ? "mean_absolute_error" : "brier_score") || !Object.hasOwn(COMPARISONS, value.comparison)) fail();
    for (const key of ["baseline", "adaptive", "difference"]) decimal(value[key], true);
    if (count(value.count) !== count(scored)) fail();
    decimal(value.baseline_sum); decimal(value.adaptive_sum);
    if (compare(value.baseline_sum, "0") < 0 || compare(value.adaptive_sum, "0") < 0) fail();
    if (count(scored) === 0n) { if (value.comparison !== "insufficient_data" || [value.baseline, value.adaptive, value.difference].some((v) => v !== null)) fail(); }
    else {
      if ([value.baseline, value.adaptive, value.difference].some((v) => v === null) || compare(value.baseline, "0") < 0 || compare(value.adaptive, "0") < 0) fail();
      const sign = compare(value.baseline, value.adaptive);
      if (compare(value.difference, "0") !== sign || value.comparison !== (sign > 0 ? "improved" : sign < 0 ? "worse" : "equal")) fail();
      if (kind === "binary_outcome" && (compare(value.baseline, "1") > 0 || compare(value.adaptive, "1") > 0)) fail();
    }
    return value;
  }
  function presentReport(report, appId) {
    if (!report || report.prospective_version !== VERSION || report.app_id !== appId || report.mode !== "prospective_registration" || report.field_validation !== "not_established" || !Array.isArray(report.groups) || !Array.isArray(report.predictions) || report.groups.length > 10000 || report.predictions.length > 10000) fail();
    timestamp(report.generated_at); checkpoint(report.checkpoint); checkedCounts(report.counts);
    const kind = kindFor(appId), eligibility = report.eligibility;
    if (!eligibility || eligibility.kind !== kind || eligibility.supported !== (kind !== "deterministic") || typeof eligibility.reason !== "string") fail();
    if (kind === "deterministic" && (report.groups.length || report.predictions.length)) fail();
    const groups = new Map();
    for (const group of report.groups) {
      if (!group || group.kind !== kind || groups.has(group.id) || !["synthetic", "field"].includes(group.data_mode)) fail();
      digest(group.id); digest(group.group_id); identifier(group.profile_id); identifier(group.subject);
      configuration(group.config); checkedCounts(group.counts); checkedMetrics(group.metrics, kind, group.counts.scored);
      groups.set(group.id, group);
    }
    const ids = new Set();
    for (const row of report.predictions) {
      presentPrediction(row, appId);
      if (ids.has(row.id)) fail(); ids.add(row.id);
      const group = groups.get(row.cohort_id);
      if (!group || group.group_id !== row.group_id || group.profile_id !== row.profile_id || group.subject !== row.subject || group.data_mode !== row.data_mode || group.model_id !== row.model_id || group.unit !== row.unit || !sameConfig(group.config, row.config)) fail();
    }
    if (count(report.counts.registered) !== BigInt(report.predictions.length)
        || count(report.counts.completed) !== BigInt(report.predictions.filter((p) => p.status === "completed").length)
        || count(report.counts.overdue) !== BigInt(report.predictions.filter((p) => p.status === "overdue").length)
        || count(report.counts.scored) !== BigInt(report.predictions.filter((p) => p.scored).length)) fail();
    for (const group of report.groups) {
      const rows = report.predictions.filter((p) => p.cohort_id === group.id);
      if (count(group.counts.registered) !== BigInt(rows.length) || count(group.counts.completed) !== BigInt(rows.filter((p) => p.status === "completed").length) || count(group.counts.scored) !== BigInt(rows.filter((p) => p.scored).length)) fail();
    }
    return report;
  }
  function presentReceipt(response, appId, expected) {
    if (!response || typeof response.replayed !== "boolean") fail();
    checkpoint(response.checkpoint);
    const row = presentPrediction(response.prediction, appId);
    if (expected?.preview) {
      const p = expected.preview;
      if (row.state_digest !== p.state_digest || row.group_id !== p.group.id || row.cohort_id !== p.group.cohort_id || compare(row.baseline, p.prediction.baseline) !== 0 || compare(row.adaptive, p.prediction.adaptive) !== 0 || !sameConfig(row.config, p.config) || count(row.trained_on_count) !== count(p.prediction.trained_on_count) || row.scoring_eligible !== p.prediction.scoring_eligible) fail();
      const proposal = {...p.proposal, ...row, baseline: row.kind === "binary_outcome" ? row.baseline === "1" : row.baseline, learning_rate: row.config.learning_rate, min_history: row.config.min_history};
      if (!sameProposal(proposal, p.proposal, row.kind) || row.training_checkpoint.head !== p.checkpoint.head || count(row.training_checkpoint.count) !== count(p.checkpoint.count)) fail();
    }
    if (expected?.predictionId) {
      if (row.id !== expected.predictionId || row.status !== "completed") fail();
      const outcome = checkedOutcome(response.outcome, row);
      const observed = typeof expected.body.observation === "boolean" ? expected.body.observation ? "1" : "0" : expected.body.observation;
      if (compare(outcome.observation, observed) !== 0 || outcome.source_id !== expected.body.source_id || timeValue(outcome.observed_at) !== timeValue(expected.body.observed_at) || outcome.id !== row.outcome.id) fail();
    }
    return response;
  }
  function requestScopeMatches(scope, current) { return Boolean(scope && current && scope.appId === current.appId && scope.generation === current.generation && scope.epoch === current.epoch); }
  function pendingRequest(previous, appId, body, newId) {
    if (previous && previous.appId === appId && previous.body === body) return previous;
    if (typeof newId !== "string" || !ID.test(newId)) fail();
    return {appId, body, requestId: newId};
  }
  const helpers = Object.freeze({VERSION, COUNT_LABELS, COMPARISONS, kindFor, outcomeInput, presentPreview, registrationBody, presentPrediction, presentReport, presentReceipt, requestScopeMatches, pendingRequest});
  if (typeof module === "object" && module.exports) module.exports = helpers;
  else root.RecognitionProspectiveData = helpers;
})(globalThis);
