"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {parseExactJSON} = require("./static/data.js");
const {presentReport, baselineInput, previewBody, presentPreview, matchesRequest, displayDecimal} = require("./static/learning-data.js");

const APP = "water.groundwater_forecast_error";
const GROUP = "a".repeat(64), STATE = "b".repeat(64);
const CHECKPOINT = {count: 8, head: "c".repeat(64)};
const COUNTS = {retained: 4, current: 3, superseded: 1, eligible: 3, evaluated: 2, pending: 1, excluded: 0, warmup: 1, scored: 1, updates: 2};

function report(binary = false) {
  const appId = binary ? "grid.warning_outcome" : APP;
  const kind = binary ? "binary_outcome" : "numeric_forecast";
  const trajectory = [
    {record_id: "first", origin_record_id: "first", issued_at: "2026-12-01T00:00:00Z", target_at: "2026-12-01T01:00:00Z", observed_at: "2026-12-01T02:00:00Z", baseline: "10", adaptive: "10", observation: "12", trained_on_count: 0, scored: false, status: "evaluated", baseline_loss: "2", adaptive_loss: "2"},
    {record_id: "second", origin_record_id: "second", issued_at: "2026-12-02T00:00:00Z", target_at: "2026-12-02T01:00:00Z", observed_at: "2026-12-02T02:00:00Z", baseline: "10", adaptive: "11", observation: "12", trained_on_count: 1, scored: true, status: "evaluated", baseline_loss: "2", adaptive_loss: "1"},
    {record_id: "pending", origin_record_id: "pending-origin", issued_at: "2026-12-03T00:00:00Z", target_at: "2026-12-03T01:00:00Z", observed_at: null, baseline: "10", adaptive: "11.5", observation: null, trained_on_count: 2, scored: false, status: "pending", baseline_loss: null, adaptive_loss: null},
  ];
  if (binary) {
    Object.assign(trajectory[0], {baseline: "0", adaptive: "0", observation: "1", baseline_loss: "1", adaptive_loss: "1"});
    Object.assign(trajectory[1], {baseline: "0", adaptive: "0.5", observation: "1", baseline_loss: "1", adaptive_loss: "0.25"});
    Object.assign(trajectory[2], {baseline: "0", adaptive: "0.75"});
  }
  const group = {
    id: GROUP, app_id: appId, profile_id: "profile-1", profile_name: "Declared profile", subject: "asset-1",
    model_id: binary ? null : "source-model-1", unit: binary ? null : "cm", contract_version: "recognition-ops-1", kind,
    counts: {...COUNTS}, trajectory, state: {updates: 2}, state_digest: STATE,
    metrics: binary ? {primary: "brier_score", baseline: "1", adaptive: "0.25", difference: "0.75", comparison: "improved"}
      : {primary: "mean_absolute_error", baseline: "2", adaptive: "1", difference: "1", comparison: "improved"},
  };
  return {
    report_version: "recognition-learning-1", app_id: appId, mode: "historical_replay",
    generated_at: "2026-12-03T01:30:00Z", checkpoint: {...CHECKPOINT},
    eligibility: {supported: true, kind, reason: "Evaluate the forecast using earlier available outcomes."},
    config: {learning_rate: "0.5", min_history: 1, explanatory_policy: "supplied chronology"},
    counts: {...COUNTS, groups: 1}, groups: [group],
  };
}

function preview(source, baseline = "20") {
  return {preview: true, app_id: source.app_id, group_id: GROUP, checkpoint: {...source.checkpoint}, generated_at: source.generated_at, config: {...source.config},
    prediction: {baseline, adaptive: "21.5", trained_on_count: 2, state_digest: STATE, kind: "numeric_forecast"}};
}

test("learning report retains pending, warm-up, exact metrics and each comparison group", () => {
  const source = report();
  source.groups[0].profile_name = '<img src=x onerror="alert(1)">';
  source.groups[0].metrics.baseline = "9007199254740993.000000000001";
  source.groups[0].metrics.adaptive = "9007199254740992.000000000001";
  const before = structuredClone(source);
  const result = presentReport(source, APP);
  assert.equal(result.groups[0].metrics.baseline, "9007199254740993.000000000001");
  assert.equal(result.groups[0].profile_name, source.groups[0].profile_name); // opaque text, never markup
  assert.equal(result.groups[0].trajectory[2].observation, null);
  assert.equal(result.groups[0].trajectory[0].scored, false);
  assert.equal(result.groups[0].trajectory[1].scored, true);
  assert.equal(result.config.explanatory_policy, "supplied chronology");
  assert.deepEqual(source, before);
});

test("malformed scope, future versions, ambiguous groups and inconsistent totals are rejected", () => {
  assert.throws(() => presentReport(report(), "climate.storm_outcome"), /inconsistent/);
  for (const mutate of [
    (x) => { x.report_version = "unreviewed-future-version"; },
    (x) => { x.mode = "proven_field_accuracy"; },
    (x) => { x.groups[0].counts.scored = 2; },
    (x) => { x.counts.pending = 0; },
    (x) => { x.groups.push(structuredClone(x.groups[0])); x.counts.groups = 2; },
    (x) => { x.groups[0].trajectory[2].record_id = "first"; },
    (x) => { x.checkpoint.count = Number.MAX_SAFE_INTEGER + 1; },
    (x) => { x.eligibility.kind = "__proto__"; },
  ]) {
    const source = report(); mutate(source);
    assert.throws(() => presentReport(source, APP), /inconsistent/);
  }
});

test("worse, equal and insufficient results remain visible and cannot become improvement", () => {
  const source = report();
  Object.assign(source.groups[0].metrics, {baseline: "1", adaptive: "2", difference: "-1", comparison: "worse"});
  assert.equal(presentReport(source, APP).groups[0].metrics.comparison, "worse");
  source.groups[0].metrics.comparison = "improved";
  assert.throws(() => presentReport(source, APP), /inconsistent/);
  Object.assign(source.groups[0].metrics, {baseline: "1", adaptive: "1.000", difference: "0", comparison: "equal"});
  assert.equal(presentReport(source, APP).groups[0].metrics.comparison, "equal");
  source.counts.scored = source.groups[0].counts.scored = 0;
  source.counts.warmup = source.groups[0].counts.warmup = 2;
  source.groups[0].trajectory[1].scored = false;
  Object.assign(source.groups[0].metrics, {baseline: null, adaptive: null, difference: null, comparison: "insufficient_data"});
  assert.equal(presentReport(source, APP).groups[0].metrics.baseline, null);
  source.groups[0].metrics.baseline = "0";
  assert.throws(() => presentReport(source, APP), /inconsistent/);
});

test("binary pending outcomes never appear as observed quiet windows or scored failures", () => {
  const source = report(true), appId = source.app_id;
  assert.equal(presentReport(source, appId).groups[0].metrics.primary, "brier_score");
  source.groups[0].trajectory[2].observation = "0";
  assert.throws(() => presentReport(source, appId), /inconsistent/);
  source.groups[0].trajectory[2].observation = null;
  source.groups[0].trajectory[2].scored = true;
  assert.throws(() => presentReport(source, appId), /inconsistent/);
  source.groups[0].trajectory[2].scored = false;
  source.groups[0].trajectory[1].adaptive = "1.01";
  assert.throws(() => presentReport(source, appId), /inconsistent/);
});

test("deterministic contracts show their reason and cannot masquerade as adaptive models", () => {
  const source = report(); source.app_id = "ai.sum_reconciliation";
  source.eligibility = {supported: false, kind: "deterministic", reason: "Arithmetic remains an exact check."};
  source.groups = [];
  source.counts = {retained: 4, current: 3, superseded: 1, eligible: 0, evaluated: 0, pending: 0, excluded: 3, warmup: 0, scored: 0, updates: 0, groups: 0};
  assert.equal(presentReport(source, source.app_id).eligibility.reason, "Arithmetic remains an exact check.");
  source.eligibility.supported = true;
  assert.throws(() => presentReport(source, source.app_id), /inconsistent/);
});

test("numeric preview inputs preserve decimal intent and binary warnings require an explicit choice", () => {
  assert.equal(baselineInput("numeric_forecast", " 9007199254740993.01 "), "9007199254740993.01");
  assert.equal(baselineInput("numeric_forecast", "-1000000000000000000"), "-1000000000000000000");
  for (const value of ["1000000000000000000.000000000001", "NaN", "Infinity", "1e4", "1.0000000000001", "", 1.2]) {
    assert.throws(() => baselineInput("numeric_forecast", value), /decimal forecast/);
  }
  assert.equal(baselineInput("binary_outcome", "false"), false);
  assert.equal(baselineInput("binary_outcome", "true"), true);
  assert.throws(() => baselineInput("binary_outcome", ""), /Choose/);
  assert.throws(() => baselineInput("binary_outcome", false), /Choose/);
});

test("preview request preserves a large checkpoint as an integer token and sends only allowed settings", () => {
  const source = report(); source.checkpoint.count = "9007199254740993";
  const raw = previewBody(source, source.groups[0], "9007199254740993.01");
  assert.match(raw, /"expected_count":9007199254740993}/);
  const body = parseExactJSON(raw);
  assert.equal(body.expected_count, "9007199254740993");
  assert.equal(body.baseline, "9007199254740993.01");
  assert.equal(body.expected_state_digest, STATE);
  assert.deepEqual(Object.keys(body).sort(), ["baseline", "expected_count", "expected_head", "expected_state_digest", "group_id", "learning_rate", "min_history"]);
});

test("preview is tied to the selected group, baseline, checkpoint and learned state", () => {
  const source = report(), response = preview(source);
  assert.equal(presentPreview(response, source, source.groups[0], "20.0").prediction.adaptive, "21.5");
  for (const mutate of [
    (x) => { x.app_id = "grid.warning_outcome"; },
    (x) => { x.group_id = "d".repeat(64); },
    (x) => { x.checkpoint.count += 1; },
    (x) => { x.prediction.state_digest = "d".repeat(64); },
    (x) => { x.config.learning_rate = "0.2"; },
    (x) => { x.prediction.baseline = "21"; },
    (x) => { x.prediction.adaptive = Infinity; },
  ]) {
    const changed = structuredClone(response); mutate(changed);
    assert.throws(() => presentPreview(changed, source, source.groups[0], "20"), /inconsistent/);
  }
});

test("an earlier request cannot repopulate the UI after lock, application change or refreshed settings", () => {
  const request = {appId: APP, generation: 7, epoch: 4};
  assert.equal(matchesRequest(request, {...request}), true);
  for (const current of [{...request, epoch: 5}, {...request, appId: "grid.warning_outcome"}, {...request, generation: 8}, {...request, appId: null}, null]) {
    assert.equal(matchesRequest(request, current), false);
  }
});

test("display rounding is labelled, preserves exact returned text and handles large integers without float conversion", () => {
  assert.deepEqual(displayDecimal("9007199254740993.1234567"), {text: "≈ 9007199254740993.123457", exact: "9007199254740993.1234567", approximate: true});
  assert.deepEqual(displayDecimal("0.00000001"), {text: "≈ 0", exact: "0.00000001", approximate: true});
  assert.equal(displayDecimal("-0.9999995").text, "≈ -1");
  assert.equal(displayDecimal("1.230000000000").text, "1.23");
  assert.equal(displayDecimal("1.230000000000").approximate, false);
  assert.throws(() => displayDecimal(1.23), /inconsistent/);
});
