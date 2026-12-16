"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {CSV_COLUMNS, subjectsFromText, positiveInteger, previewCSV, previewFile, filterCells, ratioText, presentReport} = require("./static/pilot-data.js");

const START = "2026-12-16T12:00:00.000000+05:30";
const END = "2026-12-16T13:00:00.000000+05:30";
const WARNING = "2026-12-16T05:00:00.123456Z";
const OBSERVED = "2026-12-16T08:00:00.654321Z";

function csv(rows, columns = CSV_COLUMNS) {
  const quote = (value) => /[",\r\n]/.test(value) ? '"' + value.replaceAll('"', '""') + '"' : value;
  return [columns.join(","), ...rows.map((row) => columns.map((name) => quote(String(row[name] ?? ""))).join(","))].join("\r\n") + "\r\n";
}

function input(changes = {}) {
  return {
    request_id: "request-1", subject: "asset-1", occurred_at: OBSERVED,
    forecast_window_start: START, forecast_window_end: END, warning_issued_at: WARNING,
    prediction: "false", observation: "", observed_at: "", observation_complete: "false",
    supersedes: "", sources_json: "", ...changes,
  };
}

function cohort() {
  const definitions = [
    ["asset-1", "evaluated", true, "hit"],
    ["asset-2", "evaluated", true, "correct_quiet"],
    ["asset-3", "missing", true, null],
    ["asset-4", "pending", true, null],
    ["asset-5", "policy_mismatch", true, null],
    ["asset-6", "scheduled", false, null],
  ];
  return {
    pilot: {id: "pilot-1", data_mode: "synthetic", subjects: definitions.map((item) => item[0])},
    counts: {planned: 6, due: 5, evaluated: 2, missing: 1, pending: 1, scheduled: 1, policy_mismatch: 1, source_mismatch: 0, conflict: 0},
    outcomes: {hit: 1, missed_warning: 0, false_warning: 0, correct_quiet: 1},
    ratios: {
      coverage: {numerator: 2, denominator: 5, value: "0.4"},
      precision: {numerator: 1, denominator: 1, value: "1"},
      recall: {numerator: 1, denominator: 1, value: "1"},
    },
    evaluation_modes: {prospectively_registered: 1, retrospective: 1},
    cells: definitions.map(([subject, status, due, outcome]) => ({subject, status, due, outcome, window_start: START, window_end: END, record_id: status === "missing" || status === "scheduled" ? null : `record-${subject}`, reason_codes: []})),
  };
}

test("pilot CSV distinguishes blank observations from an explicit quiet outcome", () => {
  const text = "\ufeff" + csv([
    input(),
    input({request_id: "request-2", subject: "asset-2", observation: "false", observed_at: OBSERVED, observation_complete: "true", sources_json: '["source-1",\n"source-2"]'}),
    input({request_id: "request-3", subject: "asset-3", prediction: "true", observation: "true", observed_at: OBSERVED}),
  ]);
  const preview = previewCSV(text, ["asset-1", "asset-2", "asset-3"]);
  assert.equal(preview.count, 3);
  assert.equal(preview.missing_observations, 1);
  assert.equal(preview.pending_rows, 2);
  assert.equal(preview.items[0].observation, null);
  assert.equal(preview.items[1].observation, false);
  assert.equal(preview.items[2].observation, true);
  assert.equal(preview.items[2].observation_complete, false);
  assert.equal(preview.items[0].window_start, START);
  assert.equal(preview.items[0].warning_issued_at, WARNING);
});

test("missing predictions and falsely complete observations fail before upload", () => {
  for (const prediction of ["", "False", "0"]) assert.throws(() => previewCSV(csv([input({prediction})])), /prediction must be the literal/);
  assert.throws(() => previewCSV(csv([input({observation_complete: "true"})])), /complete observation needs/);
  assert.throws(() => previewCSV(csv([input({observation: "false", observation_complete: "true"})])), /complete observation needs/);
  assert.throws(() => previewCSV(csv([input({warning_issued_at: "2026-12-16T05:00:00"})])), /explicit timezone/);
});

test("pilot preview enforces registered subjects, stable unique requests and bounded rows", () => {
  assert.throws(() => previewCSV(csv([input()]), ["different-asset"]), /outside the selected pilot/);
  assert.throws(() => previewCSV(csv([input(), input()])), /distinct request_id/);
  const rows = Array.from({length: 100}, (_, index) => input({request_id: `request-${index}`}));
  assert.equal(previewCSV(csv(rows)).count, 100);
  assert.throws(() => previewCSV(csv([...rows, input({request_id: "request-101"})])), /at most 100/);
  assert.throws(() => previewCSV("x".repeat(1_048_577)), /no larger than 1 MiB/);
});

test("malformed CSV, duplicate columns and unexpected object keys are rejected", () => {
  assert.throws(() => previewCSV(csv([input()], [...CSV_COLUMNS, "subject"])), /headers must match/);
  assert.throws(() => previewCSV(csv([input()], [...CSV_COLUMNS, "__proto__"])), /headers must match/);
  assert.throws(() => previewCSV(CSV_COLUMNS.join(",") + '\r\n"unterminated'), /unterminated quoted/);
  assert.throws(() => previewCSV(CSV_COLUMNS.join(",") + '\r\n"value"junk'), /text after a closing quote/);
  assert.throws(() => previewCSV(csv([input({sources_json: '{"unexpected":"value"}'})])), /JSON array|at most 32/);
  assert.throws(() => previewCSV(csv([input({sources_json: '["bad reference"]'})])), /valid reference IDs/);
});

test("prototype-shaped asset names stay ordinary references", () => {
  const names = subjectsFromText("constructor\ntoString,prototype");
  assert.deepEqual(names, ["constructor", "toString", "prototype"]);
  const preview = previewCSV(csv([input({subject: "constructor"})]), names);
  assert.deepEqual(preview.subjects, ["constructor"]);
  assert.equal(preview.items[0].subject, "constructor");
  assert.throws(() => subjectsFromText("asset-1\nasset-1"), /must appear once/);
  assert.throws(() => subjectsFromText("asset<script>"), /Use asset references/);
  assert.throws(() => positiveInteger("9007199254740993", "Window"), /supported range/);
  assert.equal(positiveInteger("3600", "Window"), 3600);
});

test("preview retains the original upload Blob including BOM, CRLF and timestamp precision", async () => {
  const raw = "\ufeff" + csv([input({sources_json: '["source-1", "source-2"]'})]);
  const file = new Blob([raw], {type: "text/csv"});
  const before = new Uint8Array(await file.arrayBuffer());
  const prepared = await previewFile(file, ["asset-1"]);
  assert.equal(prepared.body, file);
  assert.deepEqual(new Uint8Array(await prepared.body.arrayBuffer()), before);
  assert.equal(prepared.preview.items[0].warning_issued_at, WARNING);
  assert.equal(prepared.preview.items[0].window_start, START);
});

test("complete-cohort coverage includes missing, pending and mismatched due cells", () => {
  const report = cohort(); const before = structuredClone(report);
  const display = presentReport(report);
  assert.deepEqual(display.ratios.coverage, {fraction: "2 / 5", percentage: "40.0%"});
  assert.deepEqual(display.ratios.precision, {fraction: "1 / 1", percentage: "100.0%"});
  assert.equal(display.outcomes.correct_quiet, 1);
  assert.equal(display.counts.missing, 1);
  assert.equal(display.counts.pending, 1);
  assert.equal(display.counts.policy_mismatch, 1);
  assert.deepEqual(report, before);
  const filtered = filterCells(report.cells, {status: "missing", subject: "ASSET-3"});
  assert.equal(filtered.length, 1);
  assert.deepEqual(presentReport(report).ratios.coverage, display.ratios.coverage);
});

test("future pending evidence remains separate from the due denominator", () => {
  const report = cohort(); report.cells[3].due = false; report.counts.due = 4;
  report.ratios.coverage = {numerator: 2, denominator: 4, value: "0.5"};
  const display = presentReport(report);
  assert.equal(display.counts.pending, 1);
  assert.deepEqual(display.ratios.coverage, {fraction: "2 / 4", percentage: "50.0%"});
});

test("a missing observation cannot be rendered as quiet and inconsistent totals fail closed", () => {
  const quiet = cohort(); quiet.cells[2].outcome = "correct_quiet";
  assert.throws(() => presentReport(quiet), /cannot count as observed outcomes/);
  const missingCell = cohort(); missingCell.cells.pop();
  assert.throws(() => presentReport(missingCell), /cells and totals disagree/);
  const wrongDenominator = cohort(); wrongDenominator.ratios.coverage.denominator = 2;
  assert.throws(() => presentReport(wrongDenominator), /unexpected rate denominator/);
  const premature = cohort(); premature.cells[0].due = false;
  assert.throws(() => presentReport(premature), /must belong to a due cell/);
});

test("zero denominators remain undefined and displayed percentages use the exact fraction", () => {
  assert.deepEqual(ratioText({numerator: 0, denominator: 0, value: null}), {fraction: "0 / 0", percentage: "Not defined"});
  assert.deepEqual(ratioText({numerator: 1, denominator: 3, value: "0.333333333333"}), {fraction: "1 / 3", percentage: "33.3%"});
  assert.throws(() => ratioText({numerator: 2, denominator: 1}), /inconsistent denominator/);
  assert.throws(() => ratioText({numerator: true, denominator: 1}), /invalid count/);
});
