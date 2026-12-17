"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {parseExactJSON} = require("./static/data.js");
const {kindFor, outcomeInput, presentPreview, registrationBody, presentPrediction, presentReport, presentReceipt, requestScopeMatches, pendingRequest} = require("./static/prospective-data.js");

const APP = "water.groundwater_forecast_error", BINARY = "grid.warning_outcome";
const GROUP = "a".repeat(64), COHORT = "b".repeat(64), STATE = "c".repeat(64);
const CHECKPOINT = {count: 4, head: "d".repeat(64)};
const CONFIG = {learning_rate: "0.2", min_history: 0};

function proposal(appId = APP) {
  return {profile_id: "profile-1", subject: "asset-1", data_mode: "synthetic", ...CONFIG,
    baseline: appId === BINARY ? false : "100", forecast_source_id: "forecast-1", observation_source_id: "observation-1",
    ...(appId === BINARY ? {window_start: "2026-12-17T11:00:00Z", window_end: "2026-12-17T12:00:00Z"} : {model_id: "model-1", target_at: "2026-12-17T12:00:00Z"})};
}
function preview(appId = APP) {
  const kind = kindFor(appId);
  return {prospective_version: "recognition-prospective-1", app_id: appId, proposal: proposal(appId), generated_at: "2026-12-17T10:00:00Z", checkpoint: {...CHECKPOINT}, state_digest: STATE, preview_digest: "f".repeat(64),
    group: {id: GROUP, cohort_id: COHORT, kind, profile_id: "profile-1", subject: "asset-1", model_id: appId === BINARY ? null : "model-1", unit: appId === BINARY ? null : "cm", data_mode: "synthetic"},
    config: {...CONFIG}, prediction: {baseline: appId === BINARY ? "0" : "100", adaptive: appId === BINARY ? "0" : "100", kind, trained_on_count: 0, scoring_eligible: true, state_digest: STATE}};
}
function prediction(appId = APP) {
  const source = preview(appId), {id, ...group} = source.group;
  return {id: "forecast-id-1", created_at: "2026-12-17T10:00:00.000001Z", app_id: appId, ...group, group_id: id,
    config: {...CONFIG}, ...source.prediction, forecast_source_id: "forecast-1", observation_source_id: "observation-1", training_checkpoint: {...CHECKPOINT},
    ...(appId === BINARY ? {window_start: source.proposal.window_start, window_end: source.proposal.window_end} : {target_at: source.proposal.target_at}),
    status: "pending", outcome: null, scored: false, baseline_loss: null, adaptive_loss: null};
}
function completed(appId = APP) {
  const row = prediction(appId);
  const outcome = {id: "outcome-id-1", prediction_id: row.id, observation: appId === BINARY ? "1" : "110", observed_at: "2026-12-17T12:00:00Z", created_at: "2026-12-17T12:00:00.000001Z", source_id: "observation-1", baseline_loss: appId === BINARY ? "1" : "10", adaptive_loss: appId === BINARY ? "1" : "10", scored: true};
  return {...row, status: "completed", outcome, scored: true, baseline_loss: outcome.baseline_loss, adaptive_loss: outcome.adaptive_loss};
}
function report(appId = APP, rows = [prediction(appId)]) {
  const counts = {registered: rows.length, pending: rows.filter((r) => r.status === "pending").length, overdue: rows.filter((r) => r.status === "overdue").length, completed: rows.filter((r) => r.status === "completed").length, scored: rows.filter((r) => r.scored).length, warmup: rows.filter((r) => r.status === "completed" && !r.scored).length};
  const kind = kindFor(appId), scored = counts.scored > 0;
  const loss = appId === BINARY ? "1" : "10";
  return {prospective_version: "recognition-prospective-1", app_id: appId, mode: "prospective_registration", field_validation: "not_established", generated_at: "2026-12-17T12:00:01Z", checkpoint: {...CHECKPOINT},
    eligibility: {supported: true, kind, reason: "Compare locked estimates and complete outcomes."}, counts,
    groups: rows.length ? [{id: COHORT, group_id: GROUP, kind, profile_id: "profile-1", subject: "asset-1", model_id: appId === BINARY ? null : "model-1", unit: appId === BINARY ? null : "cm", data_mode: "synthetic", config: {...CONFIG}, counts: {...counts},
      metrics: {primary: kind === "numeric_forecast" ? "mean_absolute_error" : "brier_score", baseline: scored ? loss : null, adaptive: scored ? loss : null, difference: scored ? "0" : null, comparison: scored ? "equal" : "insufficient_data", count: counts.scored, baseline_sum: scored ? loss : "0", adaptive_sum: scored ? loss : "0"}}] : [],
    predictions: rows, filters: {profile_id: null, data_mode: null}};
}

test("all seven supported applications have an explicit prediction kind; other checks remain deterministic", () => {
  for (const app of [APP, "food_security.crop_forecast_error", "finance.stress_forecast_error", "environment.air_quality_error"]) assert.equal(kindFor(app), "numeric_forecast");
  for (const app of [BINARY, "climate.storm_outcome", "disaster.flood_warning_outcome"]) assert.equal(kindFor(app), "binary_outcome");
  assert.equal(kindFor("ai.sum_reconciliation"), "deterministic");
});

test("cold-start previews bind the proposal, mode, model state, configuration and checkpoint", () => {
  for (const appId of [APP, BINARY]) {
    const value = preview(appId), before = structuredClone(value);
    assert.equal(presentPreview(value, appId, proposal(appId)).prediction.trained_on_count, 0);
    assert.deepEqual(value, before);
    for (const change of [
      (x) => { x.proposal.data_mode = "field"; },
      (x) => { x.state_digest = "f".repeat(64); },
      (x) => { delete x.preview_digest; },
      (x) => { x.config.learning_rate = "0.5"; },
      (x) => { x.proposal.observation_source_id = "other-source"; },
      (x) => { x.prediction.scoring_eligible = false; },
      (x) => { x.proposal.created_at = "2026-12-16T00:00:00Z"; },
    ]) { const changed = structuredClone(value); change(changed); assert.throws(() => presentPreview(changed, appId, proposal(appId)), /inconsistent/); }
  }
});

test("registration requests preserve exact decimal strings and checkpoint integer tokens", () => {
  const value = preview(); value.checkpoint.count = "9007199254740993";
  value.proposal.baseline = "9007199254740993.000000000001";
  const raw = registrationBody(value), parsed = parseExactJSON(raw);
  assert.match(raw, /"expected_count":9007199254740993}/);
  assert.equal(parsed.baseline, value.proposal.baseline);
  assert.equal(parsed.expected_count, "9007199254740993");
  assert.equal(parsed.expected_state_digest, STATE);
  assert.equal(parsed.expected_preview_digest, value.preview_digest);
  assert.equal(Object.hasOwn(parsed, "created_at"), false);
});

test("pending and overdue remain unscored, and missing outcomes cannot become quiet windows", () => {
  const pending = prediction(BINARY), overdue = {...pending, id: "forecast-id-2", status: "overdue"};
  const value = report(BINARY, [pending, overdue]);
  assert.equal(presentReport(value, BINARY).counts.overdue, 1);
  assert.equal(value.counts.completed, 0);
  for (const mutate of [
    (x) => { x.predictions[0].outcome = {observation: "0"}; },
    (x) => { x.predictions[0].scored = true; },
    (x) => { x.predictions[0].baseline_loss = "0"; },
    (x) => { x.counts.pending = 2; },
    (x) => { x.counts.scored = 1; },
  ]) { const changed = structuredClone(value); mutate(changed); assert.throws(() => presentReport(changed, BINARY), /inconsistent/); }
});

test("reports separate cohorts and never promote a worse score or claim field validation", () => {
  const value = report(APP, [completed()]);
  value.predictions[0].adaptive = "98";
  value.predictions[0].adaptive_loss = value.predictions[0].outcome.adaptive_loss = "12";
  Object.assign(value.groups[0].metrics, {baseline: "10", adaptive: "12", adaptive_sum: "12", difference: "-2", comparison: "worse"});
  assert.equal(presentReport(value, APP).groups[0].metrics.comparison, "worse");
  for (const mutate of [
    (x) => { x.groups[0].metrics.comparison = "improved"; },
    (x) => { x.groups[0].data_mode = "field"; },
    (x) => { x.groups[0].config.learning_rate = "0.5"; },
    (x) => { x.predictions[0].cohort_id = "e".repeat(64); },
    (x) => { x.field_validation = "established"; },
    (x) => { x.mode = "historical_replay"; },
  ]) { const changed = structuredClone(value); mutate(changed); assert.throws(() => presentReport(changed, APP), /inconsistent/); }
});

test("recording an outcome requires an explicit boolean or an exact bounded decimal", () => {
  assert.equal(outcomeInput("binary_outcome", "false"), false);
  assert.equal(outcomeInput("binary_outcome", "true"), true);
  assert.throws(() => outcomeInput("binary_outcome", ""), /Choose/);
  assert.throws(() => outcomeInput("binary_outcome", false), /Choose/);
  assert.equal(outcomeInput("numeric_forecast", "9007199254740993.000000000001"), "9007199254740993.000000000001");
  for (const raw of [0, "", "NaN", "1e4", "1.0000000000001", "1000000000000000001"]) assert.throws(() => outcomeInput("numeric_forecast", raw), /decimal observation/);
});

test("retained receipts bind forecasts and observations to the reviewed request", () => {
  for (const appId of [APP, BINARY]) {
    const p = preview(appId), row = prediction(appId);
    const receipt = {prediction: row, checkpoint: {count: 5, head: "e".repeat(64)}, replayed: false};
    assert.equal(presentReceipt(receipt, appId, {preview: p}).prediction.id, row.id);
    const changed = structuredClone(receipt); changed.prediction.adaptive = appId === BINARY ? "0.5" : "105";
    assert.throws(() => presentReceipt(changed, appId, {preview: p}), /inconsistent/);
    const done = completed(appId), body = {observation: appId === BINARY ? true : "110.0", observed_at: "2026-12-17T17:30:00+05:30", source_id: "observation-1"};
    const outcomeReceipt = {prediction: done, outcome: done.outcome, checkpoint: {count: 6, head: "f".repeat(64)}, replayed: true};
    assert.equal(presentReceipt(outcomeReceipt, appId, {predictionId: done.id, body}).replayed, true);
    assert.throws(() => presentReceipt(outcomeReceipt, appId, {predictionId: done.id, body: {...body, source_id: "wrong"}}), /inconsistent/);
  }
});

test("time validation retains submillisecond order and rejects results recorded before their target", () => {
  const row = completed();
  row.created_at = "2026-12-17T12:00:00.000001Z";
  row.target_at = "2026-12-17T12:00:00.000002Z";
  row.outcome.observed_at = "2026-12-17T12:00:00.000002Z";
  row.outcome.created_at = "2026-12-17T12:00:00.000003Z";
  assert.equal(presentPrediction(row, APP).id, row.id);
  row.outcome.observed_at = "2026-12-17T12:00:00.000001Z";
  assert.throws(() => presentPrediction(row, APP), /inconsistent/);
});

test("uncertain retries preserve the same request body and idempotency key", () => {
  const first = pendingRequest(null, APP, '{"baseline":"100"}', "request-one");
  assert.strictEqual(pendingRequest(first, APP, first.body, "request-two"), first);
  const changed = pendingRequest(first, APP, '{"baseline":"101"}', "request-two");
  assert.equal(changed.requestId, "request-two");
  assert.equal(first.body, '{"baseline":"100"}');
  const differentApp = pendingRequest(first, BINARY, first.body, "request-three");
  assert.equal(differentApp.requestId, "request-three");
});

test("responses from a previous application, form generation or session cannot restore state", () => {
  const scope = {appId: APP, generation: 4, epoch: 3};
  assert.equal(requestScopeMatches(scope, {...scope}), true);
  for (const current of [{...scope, appId: BINARY}, {...scope, generation: 5}, {...scope, epoch: 4}, null]) assert.equal(requestScopeMatches(scope, current), false);
});
