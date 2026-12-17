"use strict";

((root) => {
  const VERSION = "recognition-learning-1";
  const DECIMAL = /^-?(?:0|[1-9]\d*)(?:\.\d+)?$/;
  const DIGEST = /^[a-f0-9]{64}$/;
  const GROUP_COUNTS = ["retained", "current", "superseded", "eligible", "evaluated", "pending", "excluded", "warmup", "scored", "updates"];
  const COUNT_LABELS = Object.freeze({
    retained: "Retained records", current: "Current records", superseded: "Earlier versions",
    eligible: "Eligible forecasts", evaluated: "Known outcomes", pending: "Awaiting outcomes",
    excluded: "Excluded records", warmup: "Warm-up outcomes", scored: "Scored outcomes",
    updates: "Outcomes learned", groups: "Comparable groups",
  });
  const COMPARISONS = Object.freeze({
    improved: "Lower error in this replay", worse: "Higher error in this replay",
    equal: "Equal error in this replay", insufficient_data: "More scored outcomes needed",
  });

  function fail() { throw new Error("The learning response is incomplete or inconsistent. Refresh the comparison."); }
  function text(value, nullable = false) {
    if (nullable && value === null) return value;
    if (typeof value !== "string" || value.length < 1 || value.length > 2000) fail();
    return value;
  }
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
  function parts(value) {
    decimal(value);
    const [whole, fraction = ""] = value.split(".");
    return {integer: BigInt(whole + fraction), scale: fraction.length};
  }
  function compare(a, b) {
    const x = parts(a), y = parts(b), scale = Math.max(x.scale, y.scale);
    const left = x.integer * (10n ** BigInt(scale - x.scale));
    const right = y.integer * (10n ** BigInt(scale - y.scale));
    return left < right ? -1 : left > right ? 1 : 0;
  }
  function timestamp(value, nullable = false) {
    if (nullable && value === null) return value;
    if (typeof value !== "string" || value.length > 48 || !/^\d{4}-\d\d-\d\dT.+(?:Z|[+-]\d\d:\d\d)$/.test(value) || !Number.isFinite(Date.parse(value))) fail();
    return value;
  }
  function checkpoint(value) {
    if (!value || typeof value !== "object" || !DIGEST.test(value.head)) fail();
    count(value.count);
    return value;
  }
  function checkedCounts(value, top = false) {
    if (!value || typeof value !== "object") fail();
    for (const key of GROUP_COUNTS) count(value[key]);
    if (top) count(value.groups);
    if (count(value.retained) !== count(value.current) + count(value.superseded)
        || count(value.current) !== count(value.eligible) + count(value.excluded)
        || count(value.eligible) !== count(value.evaluated) + count(value.pending)
        || count(value.evaluated) !== count(value.warmup) + count(value.scored)
        || count(value.updates) !== count(value.evaluated)) fail();
    return {...value};
  }
  function checkedMetrics(value, kind, scored) {
    if (!value || typeof value !== "object" || value.primary !== (kind === "numeric_forecast" ? "mean_absolute_error" : "brier_score") || !Object.hasOwn(COMPARISONS, value.comparison)) fail();
    for (const key of ["baseline", "adaptive", "difference"]) decimal(value[key], true);
    if (count(scored) === 0n) {
      if (value.comparison !== "insufficient_data" || [value.baseline, value.adaptive, value.difference].some((item) => item !== null)) fail();
    } else {
      if ([value.baseline, value.adaptive, value.difference].some((item) => item === null)
          || compare(value.baseline, "0") < 0 || compare(value.adaptive, "0") < 0) fail();
      const sign = compare(value.difference, "0");
      if (sign !== compare(value.baseline, value.adaptive)) fail();
      if (value.comparison !== (sign > 0 ? "improved" : sign < 0 ? "worse" : "equal")) fail();
      if (kind === "binary_outcome" && (compare(value.baseline, "1") > 0 || compare(value.adaptive, "1") > 0)) fail();
    }
    return {...value};
  }
  function checkedTrajectory(rows, kind) {
    if (!Array.isArray(rows) || rows.length > 10000) fail();
    const seen = new Set();
    return rows.map((row) => {
      if (!row || typeof row !== "object" || typeof row.scored !== "boolean" || !["evaluated", "pending"].includes(row.status)) fail();
      text(row.record_id); text(row.origin_record_id);
      if (seen.has(row.record_id)) fail();
      seen.add(row.record_id);
      timestamp(row.issued_at); timestamp(row.target_at); timestamp(row.observed_at, true);
      decimal(row.baseline); decimal(row.adaptive); decimal(row.observation, true);
      decimal(row.baseline_loss, true); decimal(row.adaptive_loss, true); count(row.trained_on_count);
      if (row.status === "pending" && (row.scored || row.observation !== null || row.baseline_loss !== null || row.adaptive_loss !== null)) fail();
      if (row.status === "evaluated" && (row.observation === null || row.observed_at === null || row.baseline_loss === null || row.adaptive_loss === null)) fail();
      if (row.baseline_loss !== null && (compare(row.baseline_loss, "0") < 0 || compare(row.adaptive_loss, "0") < 0)) fail();
      if (kind === "binary_outcome") {
        if (!["0", "1"].includes(row.baseline) || compare(row.adaptive, "0") < 0 || compare(row.adaptive, "1") > 0 || (row.observation !== null && !["0", "1"].includes(row.observation))) fail();
      }
      return {...row};
    });
  }
  function config(value) {
    if (!value || typeof value !== "object") fail();
    decimal(value.learning_rate);
    if (compare(value.learning_rate, "0") <= 0 || compare(value.learning_rate, "1") > 0 || !Number.isSafeInteger(value.min_history) || value.min_history < 0 || value.min_history > 1000) fail();
    return {...value};
  }
  function presentReport(report, appId) {
    if (!report || report.report_version !== VERSION || report.app_id !== appId || report.mode !== "historical_replay" || !Array.isArray(report.groups) || report.groups.length > 10000) fail();
    const eligibility = report.eligibility;
    if (!eligibility || typeof eligibility.supported !== "boolean" || !["numeric_forecast", "binary_outcome", "deterministic"].includes(eligibility.kind)) fail();
    text(eligibility.reason);
    if (eligibility.supported !== (eligibility.kind !== "deterministic") || (!eligibility.supported && report.groups.length)) fail();
    timestamp(report.generated_at); checkpoint(report.checkpoint);
    const settings = config(report.config), counts = checkedCounts(report.counts, true);
    if (count(counts.groups) !== BigInt(report.groups.length)) fail();
    const ids = new Set();
    const groups = report.groups.map((group) => {
      if (!group || group.app_id !== appId || group.kind !== eligibility.kind || !DIGEST.test(group.id) || ids.has(group.id) || !DIGEST.test(group.state_digest) || !group.state || typeof group.state !== "object") fail();
      ids.add(group.id);
      for (const key of ["profile_id", "profile_name", "subject", "contract_version"]) text(group[key]);
      text(group.model_id, true); text(group.unit, true);
      const localCounts = checkedCounts(group.counts);
      const trajectory = checkedTrajectory(group.trajectory, group.kind);
      if (BigInt(trajectory.length) !== count(localCounts.eligible)
          || BigInt(trajectory.filter((row) => row.status === "evaluated").length) !== count(localCounts.evaluated)
          || BigInt(trajectory.filter((row) => row.scored).length) !== count(localCounts.scored)) fail();
      return {...group, counts: localCounts, metrics: checkedMetrics(group.metrics, group.kind, localCounts.scored), trajectory};
    });
    return {...report, counts, config: settings, groups};
  }
  function baselineInput(kind, raw) {
    if (kind === "binary_outcome") {
      if (raw !== "true" && raw !== "false") throw new Error("Choose whether the original warning predicts an event.");
      return raw === "true";
    }
    if (kind !== "numeric_forecast") throw new Error("This application has no adaptive forecast preview.");
    const value = typeof raw === "string" ? raw.trim() : "";
    if (!value || value.length > 80 || !DECIMAL.test(value) || (value.split(".")[1] || "").length > 12 || compare(value, "-1000000000000000000") < 0 || compare(value, "1000000000000000000") > 0) {
      throw new Error("Enter a decimal forecast with at most twelve decimal places and magnitude at most 1e18.");
    }
    return value;
  }
  function previewBody(report, group, baseline) {
    // The audit count may exceed JavaScript's safe integer range. Preserve its
    // validated integer token in the request rather than rounding or quoting it.
    checkpoint(report.checkpoint);
    if (!DIGEST.test(group.state_digest)) fail();
    const body = {group_id: group.id, baseline, learning_rate: report.config.learning_rate,
      min_history: report.config.min_history, expected_head: report.checkpoint.head,
      expected_state_digest: group.state_digest};
    return JSON.stringify(body).slice(0, -1) + ',"expected_count":' + count(report.checkpoint.count).toString() + "}";
  }
  function presentPreview(response, report, group, baseline) {
    if (!response || response.preview !== true || response.app_id !== report.app_id || response.group_id !== group.id) fail();
    checkpoint(response.checkpoint); timestamp(response.generated_at);
    const settings = config(response.config);
    if (settings.learning_rate !== report.config.learning_rate || settings.min_history !== report.config.min_history) fail();
    if (response.checkpoint.head !== report.checkpoint.head || count(response.checkpoint.count) !== count(report.checkpoint.count)) fail();
    const value = response.prediction;
    if (!value || value.kind !== group.kind || value.state_digest !== group.state_digest) fail();
    decimal(value.baseline); decimal(value.adaptive); count(value.trained_on_count);
    const expected = typeof baseline === "boolean" ? (baseline ? "1" : "0") : baseline;
    if (compare(value.baseline, expected) !== 0) fail();
    if (value.kind === "binary_outcome" && (compare(value.adaptive, "0") < 0 || compare(value.adaptive, "1") > 0)) fail();
    return {...response, prediction: {...value}};
  }
  function matchesRequest(request, current) {
    return Boolean(request && current && request.appId === current.appId && request.generation === current.generation && request.epoch === current.epoch);
  }
  function displayDecimal(value, places = 6) {
    decimal(value);
    if (!Number.isSafeInteger(places) || places < 0 || places > 12) fail();
    const negative = value.startsWith("-");
    const unsigned = negative ? value.slice(1) : value;
    const [whole, fraction = ""] = unsigned.split(".");
    const kept = fraction.slice(0, places).padEnd(places, "0");
    const removed = fraction.slice(places);
    let scaled = BigInt(whole + kept);
    if (removed && removed[0] >= "5") scaled += 1n;
    let digits = scaled.toString().padStart(places + 1, "0");
    if (places) digits = digits.slice(0, -places) + "." + digits.slice(-places);
    if (digits.includes(".")) digits = digits.replace(/0+$/, "").replace(/\.$/, "");
    const rounded = (negative && scaled !== 0n ? "-" : "") + digits;
    const approximate = compare(value, rounded) !== 0;
    return {text: (approximate ? "≈ " : "") + rounded, exact: value, approximate};
  }
  const helpers = Object.freeze({VERSION, COUNT_LABELS, COMPARISONS, presentReport, baselineInput, previewBody, presentPreview, matchesRequest, displayDecimal});
  if (typeof module === "object" && module.exports) module.exports = helpers;
  else root.RecognitionLearningData = helpers;
})(globalThis);
