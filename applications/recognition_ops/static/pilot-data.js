"use strict";

// Pure input/summary helpers. Evidence is submitted and exported as original bytes.
((root) => {
  const IDENTIFIER = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$/;
  const REQUIRED_COLUMNS = Object.freeze([
    "request_id", "subject", "occurred_at", "forecast_window_start", "forecast_window_end",
    "warning_issued_at", "prediction", "observation", "observed_at", "observation_complete",
  ]);
  const CSV_COLUMNS = Object.freeze([...REQUIRED_COLUMNS, "supersedes", "sources_json"]);
  const CELL_STATUSES = Object.freeze({
    evaluated: "Evaluated", missing: "Missing record", pending: "Pending evidence",
    scheduled: "Scheduled", policy_mismatch: "Policy mismatch",
    source_mismatch: "Source mismatch", conflict: "Conflicting records",
  });
  const OUTCOMES = Object.freeze({
    hit: "Warning and outage", missed_warning: "Outage without warning",
    false_warning: "Warning, no outage", correct_quiet: "No warning or outage",
  });
  const COUNT_FIELDS = Object.freeze([
    "planned", "due", "evaluated", "missing", "pending", "scheduled",
    "policy_mismatch", "source_mismatch", "conflict",
  ]);

  function subjectsFromText(text) {
    const subjects = String(text).split(/[\r\n,]+/).map((value) => value.trim()).filter(Boolean);
    if (!subjects.length) throw new Error("List at least one asset or subject reference.");
    if (subjects.some((value) => !IDENTIFIER.test(value))) throw new Error("Use asset references of at most 120 letters, digits, dots, colons, underscores or hyphens, beginning with a letter or digit.");
    if (new Set(subjects).size !== subjects.length) throw new Error("Each asset or subject reference must appear once in the plan.");
    return subjects;
  }

  function positiveInteger(text, label) {
    const raw = String(text).trim();
    const value = Number(raw);
    if (!/^[1-9]\d*$/.test(raw) || !Number.isSafeInteger(value)) throw new Error(`${label}: use an explicit positive integer within the supported range.`);
    return value;
  }

  function readCSV(text) {
    if (typeof text !== "string" || new TextEncoder().encode(text).byteLength > 1_048_576) throw new Error("Choose a CSV file no larger than 1 MiB.");
    const source = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
    const rows = [];
    let row = []; let field = ""; let quoted = false; let closedQuote = false; let touched = false;
    const finishField = () => { row.push(field); field = ""; closedQuote = false; touched = false; };
    const finishRow = () => {
      if (row.length || field || touched || closedQuote) { finishField(); rows.push(row); }
      row = []; field = ""; closedQuote = false; touched = false;
      if (rows.length > 101) throw new Error("Import at most 100 records per CSV batch.");
    };
    for (let index = 0; index < source.length; index += 1) {
      const character = source[index];
      if (quoted) {
        if (character === '"') {
          if (source[index + 1] === '"') { field += '"'; index += 1; }
          else { quoted = false; closedQuote = true; }
        } else field += character;
        continue;
      }
      if (character === ",") { finishField(); continue; }
      if (character === "\r" || character === "\n") {
        finishRow();
        if (character === "\r" && source[index + 1] === "\n") index += 1;
        continue;
      }
      if (closedQuote) throw new Error("CSV has text after a closing quote. Check its quoting and column separators.");
      if (character === '"') {
        if (field || touched) throw new Error("CSV quotes must enclose the entire field.");
        quoted = true; touched = true;
      } else { field += character; touched = true; }
    }
    if (quoted) throw new Error("CSV contains an unterminated quoted field.");
    finishRow();
    return rows;
  }

  function booleanCell(value, label, row, nullable = false) {
    if (nullable && value === "") return null;
    if (value === "true") return true;
    if (value === "false") return false;
    throw new Error(`CSV row ${row}: ${label} must be the literal true or false${nullable ? ", or blank while unresolved" : ""}.`);
  }

  function timestampCell(value, label, row, nullable = false) {
    if (nullable && value === "") return null;
    if (typeof value !== "string" || value.length > 40 || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/.test(value) || !Number.isFinite(Date.parse(value))) {
      throw new Error(`CSV row ${row}: ${label} needs a timestamp with an explicit timezone offset.`);
    }
    return value;
  }

  function previewCSV(text, plannedSubjects) {
    const rows = readCSV(text);
    if (rows.length < 2) throw new Error("Import between 1 and 100 records; the CSV needs a header and data rows.");
    const columns = rows.shift();
    const allowedColumns = new Set(CSV_COLUMNS);
    if (new Set(columns).size !== columns.length || REQUIRED_COLUMNS.some((column) => !columns.includes(column)) || columns.some((column) => !allowedColumns.has(column))) {
      throw new Error("CSV headers must match the pilot template, with no duplicate or unsupported columns.");
    }
    const allowedSubjects = plannedSubjects ? new Set(plannedSubjects) : null;
    const requestIds = new Set(); const subjects = new Set(); const items = [];
    for (let index = 0; index < rows.length; index += 1) {
      const row = rows[index]; const line = index + 2;
      if (row.length !== columns.length) throw new Error(`CSV row ${line}: the number of fields does not match the header.`);
      // Column names are checked against the fixed contract before construction.
      const cells = Object.fromEntries(columns.map((column, position) => [column, row[position]]));
      if (!IDENTIFIER.test(cells.request_id) || !IDENTIFIER.test(cells.subject)) throw new Error(`CSV row ${line}: request_id and subject must be valid stable identifiers.`);
      if (requestIds.has(cells.request_id)) throw new Error(`CSV row ${line}: each row must have a distinct request_id.`);
      if (allowedSubjects && !allowedSubjects.has(cells.subject)) throw new Error(`CSV row ${line}: the subject is outside the selected pilot's registered population.`);
      if (cells.supersedes && !IDENTIFIER.test(cells.supersedes)) throw new Error(`CSV row ${line}: supersedes must name a valid retained record ID.`);
      if (cells.sources_json) {
        let references;
        try { references = JSON.parse(cells.sources_json); } catch (_error) { throw new Error(`CSV row ${line}: sources_json must be a JSON array of reference IDs.`); }
        if (!Array.isArray(references) || references.length > 32 || references.some((value) => typeof value !== "string" || !IDENTIFIER.test(value))) {
          throw new Error(`CSV row ${line}: sources_json must contain at most 32 valid reference IDs.`);
        }
      }
      const item = {
        request_id: cells.request_id, subject: cells.subject,
        occurred_at: timestampCell(cells.occurred_at, "occurred_at", line),
        window_start: timestampCell(cells.forecast_window_start, "forecast_window_start", line),
        window_end: timestampCell(cells.forecast_window_end, "forecast_window_end", line),
        warning_issued_at: timestampCell(cells.warning_issued_at, "warning_issued_at", line),
        prediction: booleanCell(cells.prediction, "prediction", line),
        observation: booleanCell(cells.observation, "observation", line, true),
        observed_at: timestampCell(cells.observed_at, "observed_at", line, true),
        observation_complete: booleanCell(cells.observation_complete, "observation_complete", line),
        supersedes: cells.supersedes || null,
      };
      if (item.observation_complete && (item.observation === null || item.observed_at === null)) throw new Error(`CSV row ${line}: a complete observation needs an explicit event value and observation timestamp.`);
      requestIds.add(item.request_id); subjects.add(item.subject); items.push(item);
    }
    return {
      count: items.length, subjects: [...subjects], items,
      missing_observations: items.filter((item) => item.observation === null).length,
      pending_rows: items.filter((item) => item.observation === null || item.observed_at === null || !item.observation_complete).length,
      completions: items.filter((item) => item.supersedes !== null).length,
    };
  }

  async function previewFile(file, plannedSubjects) {
    if (!file || typeof file.text !== "function" || file.size > 1_048_576) throw new Error("Choose a CSV file no larger than 1 MiB.");
    const preview = previewCSV(await file.text(), plannedSubjects);
    // Return the same Blob/File for fetch; never reconstruct CSV from a preview.
    return {body: file, preview};
  }

  function filterCells(cells, {status = "", subject = ""} = {}) {
    const search = String(subject).trim().toLowerCase();
    return cells.filter((cell) => (!status || cell.status === status) && (!search || cell.subject.toLowerCase().includes(search)));
  }

  function count(value) {
    if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) throw new Error("The cohort report contains an invalid count; no partial totals were displayed.");
    return value;
  }

  function ratioText(ratio) {
    const numerator = count(ratio?.numerator); const denominator = count(ratio?.denominator);
    if (numerator > denominator) throw new Error("The cohort report contains an inconsistent denominator.");
    if (!denominator) return {fraction: `${numerator} / ${denominator}`, percentage: "Not defined"};
    const denominatorExact = BigInt(denominator);
    const tenths = (BigInt(numerator) * 1000n + denominatorExact / 2n) / denominatorExact;
    return {fraction: `${numerator} / ${denominator}`, percentage: `${tenths / 10n}.${tenths % 10n}%`};
  }

  function presentReport(report) {
    if (!report || !report.pilot || !Array.isArray(report.cells) || !report.counts || !report.outcomes || !report.ratios || !report.evaluation_modes) throw new Error("The server returned an incomplete cohort report.");
    const counts = Object.fromEntries(COUNT_FIELDS.map((name) => [name, count(report.counts[name])]));
    const outcomes = Object.fromEntries(Object.keys(OUTCOMES).map((name) => [name, count(report.outcomes[name])]));
    const modes = {
      prospectively_registered: count(report.evaluation_modes.prospectively_registered),
      retrospective: count(report.evaluation_modes.retrospective),
    };
    const statusCounts = new Map(Object.keys(CELL_STATUSES).map((name) => [name, 0]));
    const outcomeCounts = new Map(Object.keys(OUTCOMES).map((name) => [name, 0]));
    let due = 0;
    for (const cell of report.cells) {
      if (!cell || !statusCounts.has(cell.status) || typeof cell.due !== "boolean" || typeof cell.subject !== "string") throw new Error("The cohort report contains an unsupported cell state.");
      statusCounts.set(cell.status, statusCounts.get(cell.status) + 1);
      if (cell.due) due += 1;
      if (cell.status === "evaluated") {
        if (!cell.due || !outcomeCounts.has(cell.outcome)) throw new Error("An evaluated outcome must belong to a due cell.");
        outcomeCounts.set(cell.outcome, outcomeCounts.get(cell.outcome) + 1);
      } else if (cell.outcome !== null) throw new Error("Missing or unresolved cells cannot count as observed outcomes.");
    }
    if (report.cells.length !== counts.planned || due !== counts.due || counts.due > counts.planned || counts.evaluated > counts.due || modes.prospectively_registered + modes.retrospective !== counts.evaluated || [...statusCounts].some(([name, value]) => counts[name] !== value) || [...outcomeCounts].some(([name, value]) => outcomes[name] !== value)) {
      throw new Error("The cohort report's cells and totals disagree; refresh before interpreting it.");
    }
    const fractions = {
      coverage: [counts.evaluated, counts.due],
      precision: [outcomes.hit, outcomes.hit + outcomes.false_warning],
      recall: [outcomes.hit, outcomes.hit + outcomes.missed_warning],
    };
    const ratios = {};
    for (const [name, expected] of Object.entries(fractions)) {
      const ratio = report.ratios[name];
      if (!ratio || ratio.numerator !== expected[0] || ratio.denominator !== expected[1]) throw new Error("The cohort report uses an unexpected rate denominator.");
      ratios[name] = ratioText(ratio);
    }
    return {counts, outcomes, modes, ratios};
  }

  const helpers = Object.freeze({CSV_COLUMNS, CELL_STATUSES, OUTCOMES, subjectsFromText, positiveInteger, previewCSV, previewFile, filterCells, ratioText, presentReport});
  if (typeof module === "object" && module.exports) module.exports = helpers;
  else root.RecognitionPilotData = helpers;
})(globalThis);
