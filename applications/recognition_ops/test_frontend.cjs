"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {parseExactJSON, originalJSONBlob, completionInputs, PrecisionError} = require("./static/data.js");

test("large integers remain exact text while ordinary values retain their types", () => {
  const result = parseExactJSON('{"maximum":1000000000000000000,"next":9007199254740993,"negative":-9007199254740993,"safe":9007199254740991,"fraction":0.5,"text":"9007199254740993","truth":true,"missing":null}');
  assert.equal(result.maximum, "1000000000000000000");
  assert.equal(result.next, "9007199254740993");
  assert.equal(result.negative, "-9007199254740993");
  assert.equal(result.safe, 9007199254740991);
  assert.equal(result.fraction, 0.5);
  assert.equal(result.text, "9007199254740993");
  assert.equal(result.truth, true);
  assert.equal(result.missing, null);
});

test("nested values and exponent tokens are preserved without rounded substitution", () => {
  const result = parseExactJSON('{"inputs":{"counts":[9007199254740993,1e18,12]}}');
  assert.deepEqual(result.inputs.counts, ["9007199254740993", "1e18", 12]);
  assert.throws(() => parseExactJSON('{"value":1e999}'), /non-finite/);
});

test("browsers without reviver source reject unsafe integers and accept safe JSON", () => {
  const oldParser = (text, reviver) => JSON.parse(text, (key, value) => reviver(key, value));
  assert.deepEqual(parseExactJSON('{"count":12,"label":"safe"}', oldParser), {count: 12, label: "safe"});
  assert.throws(() => parseExactJSON('{"count":9007199254740993}', oldParser), PrecisionError);
});

test("history export preserves original UTF-8 bytes, number tokens and whitespace", async () => {
  const raw = '{\n  "count": 9007199254740993, "maximum":1000000000000000000, "label":"Δ", "checkpoint":"abc"\n}\n';
  const response = new Response(raw, {headers: {"Content-Type": "application/json; charset=utf-8"}});
  const blob = await originalJSONBlob(response);
  assert.equal(await blob.text(), raw);
  assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), new TextEncoder().encode(raw));
  await assert.rejects(() => originalJSONBlob(new Response("<html>not an export</html>", {headers: {"Content-Type": "text/html"}})), /JSON history export/);
});

test("pending completion preserves every frozen timestamp and original input", () => {
  const original = {
    prediction: true, observation: null,
    forecast_window_start: "2026-12-16T12:00:00+05:30",
    forecast_window_end: "2026-12-16T14:00:00+05:30",
    warning_issued_at: "2026-12-16T05:00:00.123456Z",
    observed_at: null, observation_complete: false,
  };
  const before = structuredClone(original);
  const updates = {observation: true, observed_at: "2026-12-16T08:45:00.000Z", observation_complete: true};
  const result = completionInputs(original, updates, ["observation", "observed_at", "observation_complete"]);
  assert.deepEqual(result, {...before, ...updates});
  assert.deepEqual(original, before);
  assert.equal(result.warning_issued_at, "2026-12-16T05:00:00.123456Z");
  assert.equal(result.forecast_window_start, "2026-12-16T12:00:00+05:30");
  assert.throws(() => completionInputs(original, {prediction: false}, ["observation"]), /declared observation fields/);
});

test("logistics completion retains the imported schedule verbatim", () => {
  const original = {scheduled_arrival: "2026-12-16T12:00:00+05:30", actual_arrival: null};
  const result = completionInputs(original, {actual_arrival: "2026-12-16T06:15:00.000Z"}, ["actual_arrival"]);
  assert.equal(result.scheduled_arrival, original.scheduled_arrival);
  assert.equal(result.actual_arrival, "2026-12-16T06:15:00.000Z");
  assert.equal(original.actual_arrival, null);
});
