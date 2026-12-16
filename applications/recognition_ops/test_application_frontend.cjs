"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {parseExactJSON} = require("./static/data.js");
const {selection, matchesSelection, presentPreview, presentReceipts, presentReport} = require("./static/application-data.js");

const APP = "food_security.crop_forecast_error";
const CHECKPOINT = {count: 4, head: "a".repeat(64)};
const COUNTS = {
  retained: 4, current: 3, superseded: 1, accepted: 1, needs_review: 1,
  insufficient_evidence: 1, pending: 1, other_insufficient: 0,
  reviewed: 1, unreviewed: 2, unreviewed_needs_review: 1,
};

function preview() {
  return {
    preview: true, app_id: APP,
    rows: [
      {row: 2, request_id: "first", replayed: false, result: {status: "accepted", reason_codes: ["within_policy"], metrics: {difference: "9007199254740993"}}},
      {row: 3, request_id: "second", replayed: true, result: {status: "insufficient_evidence", reason_codes: ["missing_observation"], metrics: {}}},
    ],
    summary: {accepted: 1, needs_review: 0, insufficient_evidence: 1},
    checkpoint: CHECKPOINT, evaluated_at: "2026-12-16T08:00:00.123456Z",
  };
}

function report() {
  const group = (id, unit) => ({
    profile_id: id, profile_name: id, unit, contract_version: "recognition-ops-1",
    policy: {max_error: "0.5", unit}, counts: {...COUNTS},
    reason_counts: {within_policy: 1, forecast_error_exceeds_policy: 1, missing_observation: 1},
    review_counts: {unreviewed: 2, acknowledged: 1, investigating: 0, resolved: 0},
    metrics: {absolute_error: {unit, count: 2, sum: "9007199254740993.01", max: "9007199254740993", mean: {numerator: "9007199254740993.01", denominator: "2"}}},
  });
  const counts = Object.fromEntries(Object.entries(COUNTS).map(([key, value]) => [key, value * 2]));
  return {app_id: APP, scope: "uploaded_records", population_coverage: "unknown", counts, groups: [group("profile-kg", "kg"), group("profile-t", "t")], checkpoint: CHECKPOINT};
}

test("application upload keeps the original Blob and invalidates on file or application changes", async () => {
  const raw = '\ufeffrequest_id,value,occurred_at\r\nfirst,9007199254740993,2026-12-16T08:00:00.123456Z\r\n';
  const file = new Blob([raw], {type: "text/csv"});
  const candidate = selection(APP, file);
  assert.equal(candidate.file, file);
  assert.deepEqual(new Uint8Array(await candidate.file.arrayBuffer()), new Uint8Array(await file.arrayBuffer()));
  assert.equal(matchesSelection(candidate, APP, file), true);
  assert.equal(matchesSelection(candidate, "grid.warning_outcome", file), false);
  assert.equal(matchesSelection(candidate, APP, new Blob([raw])), false);
  assert.equal(matchesSelection(null, APP, file), false);
  assert.throws(() => selection(APP, new Blob([])), /non-empty/);
  assert.throws(() => selection(APP, new Blob(["x".repeat(1_048_577)])), /1 MiB/);
});

test("preview retains server outcome distinctions and exact numeric metrics", () => {
  const response = preview(); const before = structuredClone(response);
  const result = presentPreview(response, APP);
  assert.equal(result.rows[0].metrics.difference, "9007199254740993");
  assert.equal(result.rows[1].label, "Insufficient evidence");
  assert.equal(result.rows[1].replayed, true);
  assert.deepEqual(result.summary, {accepted: 1, needs_review: 0, insufficient_evidence: 1});
  assert.equal(result.evaluatedAt, "2026-12-16T08:00:00.123456Z");
  assert.deepEqual(response, before);
});

test("inconsistent or differently scoped preview responses cannot enable an import", () => {
  assert.throws(() => presentPreview(preview(), "grid.warning_outcome"), /unexpected batch preview/);
  const counts = preview(); counts.summary.accepted = 2;
  assert.throws(() => presentPreview(counts, APP), /totals disagree/);
  const duplicate = preview(); duplicate.rows[1].request_id = "first";
  assert.throws(() => presentPreview(duplicate, APP), /inconsistent preview rows/);
  const row = preview(); row.rows[1].row = 40;
  assert.throws(() => presentPreview(row, APP), /inconsistent preview rows/);
  const status = preview(); status.rows[0].result.status = "__proto__";
  assert.throws(() => presentPreview(status, APP), /unexpected application outcome/);
});

test("final receipt outcomes can differ from the preview and retain replay distinctions", () => {
  const response = {app_id: APP, items: [
    {replayed: false, record: {id: "record-one", app_id: APP, result: {status: "needs_review", reason_codes: ["forecast_error_exceeds_policy"]}}},
    {replayed: true, record: {id: "record-two", app_id: APP, result: {status: "insufficient_evidence"}}},
  ]};
  const result = presentReceipts(response, APP, 2);
  assert.deepEqual(result.summary, {accepted: 0, needs_review: 1, insufficient_evidence: 1});
  assert.equal(result.created, 1); assert.equal(result.replayed, 1);
  assert.throws(() => presentReceipts(response, APP, 3), /Inspect retained records/);
  response.items[0].record.app_id = "grid.warning_outcome";
  assert.throws(() => presentReceipts(response, APP, 2), /unexpected receipt/);
});

test("reports preserve profile and unit groups, exact fractions and pending as a subset", () => {
  const source = report(); const before = structuredClone(source);
  const result = presentReport(source, APP);
  assert.equal(result.groups.length, 2);
  assert.deepEqual(result.groups.map((group) => group.unit), ["kg", "t"]);
  assert.deepEqual(result.groups[0].metrics.absolute_error.mean, {numerator: "9007199254740993.01", denominator: "2"});
  assert.equal(result.counts.insufficient_evidence, 2);
  assert.equal(result.counts.pending, 2);
  assert.equal(result.population_coverage, "unknown");
  assert.deepEqual(source, before);
  source.counts.pending = 3;
  assert.throws(() => presentReport(source, APP), /outcomes are inconsistent/);
});

test("report counts use exact large integer tokens without displaying rounded totals", () => {
  const source = report(); source.groups = [];
  source.counts = parseExactJSON('{"retained":9007199254740993,"current":9007199254740993,"superseded":0,"accepted":9007199254740993,"needs_review":0,"insufficient_evidence":0,"pending":0,"other_insufficient":0,"reviewed":0,"unreviewed":9007199254740993,"unreviewed_needs_review":0}');
  assert.equal(presentReport(source, APP).counts.current, "9007199254740993");
  source.counts.current = Number.MAX_SAFE_INTEGER + 1;
  assert.throws(() => presentReport(source, APP), /no rounded total/);
});
