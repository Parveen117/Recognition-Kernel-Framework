"use strict";

((root) => {
  const MAX_BYTES = 1_048_576;
  const MAX_ROWS = 100;
  const STATUS_LABELS = Object.freeze({
    accepted: "Within configured rule",
    needs_review: "Needs review",
    insufficient_evidence: "Insufficient evidence",
  });
  const COUNT_LABELS = Object.freeze({
    retained: "Retained records", current: "Current records", superseded: "Earlier versions",
    accepted: STATUS_LABELS.accepted, needs_review: STATUS_LABELS.needs_review,
    insufficient_evidence: STATUS_LABELS.insufficient_evidence,
    pending: "Awaiting outcome evidence", other_insufficient: "Other insufficient evidence",
    reviewed: "With operator follow-up", unreviewed: "Without operator follow-up",
    unreviewed_needs_review: "Needs review without follow-up",
  });

  function selection(appId, file) {
    if (!appId) throw new Error("Select an application first.");
    if (!file || typeof file.arrayBuffer !== "function") throw new Error("Choose a CSV file first.");
    if (!Number.isSafeInteger(file.size) || file.size < 1) throw new Error("Choose a non-empty CSV file.");
    if (file.size > MAX_BYTES) throw new Error("Choose a file no larger than 1 MiB.");
    // Keep the original Blob. Decoding and re-encoding a CSV could change its
    // BOM, line endings, or exact numeric and timestamp representations.
    return Object.freeze({appId, file});
  }

  function matchesSelection(candidate, appId, file) {
    return Boolean(candidate && candidate.appId === appId && candidate.file === file);
  }

  function outcome(result) {
    if (!result || !Object.hasOwn(STATUS_LABELS, result.status)) throw new Error("The server returned an unexpected application outcome.");
    return {
      status: result.status,
      label: STATUS_LABELS[result.status],
      reasons: Array.isArray(result.reason_codes) ? result.reason_codes.slice() : [],
      metrics: result.metrics || {},
    };
  }

  function presentPreview(response, appId) {
    if (!response || response.preview !== true || response.app_id !== appId || !Array.isArray(response.rows) || response.rows.length < 1 || response.rows.length > MAX_ROWS) {
      throw new Error("The server returned an unexpected batch preview. Preview the selected file again.");
    }
    const summary = {accepted: 0, needs_review: 0, insufficient_evidence: 0};
    const seen = new Set();
    const rows = response.rows.map((item, index) => {
      if (item.row !== index + 2 || typeof item.request_id !== "string" || !item.request_id || seen.has(item.request_id) || typeof item.replayed !== "boolean") {
        throw new Error("The server returned inconsistent preview rows. Preview the selected file again.");
      }
      seen.add(item.request_id);
      const result = outcome(item.result);
      summary[result.status] += 1;
      return {row: item.row, requestId: item.request_id, replayed: item.replayed, ...result};
    });
    for (const [key, value] of Object.entries(summary)) {
      if (response.summary?.[key] !== value) throw new Error("The preview rows and outcome totals disagree. Preview the selected file again.");
    }
    return {rows, summary, checkpoint: response.checkpoint, evaluatedAt: response.evaluated_at};
  }

  function presentReceipts(response, appId, expectedCount) {
    if (!response || response.app_id !== appId || !Array.isArray(response.items) || response.items.length !== expectedCount) {
      throw new Error("The server returned an unexpected receipt count. Inspect retained records before retrying this unchanged file.");
    }
    const summary = {accepted: 0, needs_review: 0, insufficient_evidence: 0};
    let replayed = 0;
    const rows = response.items.map((item, index) => {
      const record = item.record;
      if (!record || record.app_id !== appId || typeof record.id !== "string" || typeof item.replayed !== "boolean") {
        throw new Error("The server returned an unexpected receipt. Inspect retained records before retrying this unchanged file.");
      }
      const result = outcome(record.result);
      summary[result.status] += 1;
      if (item.replayed) replayed += 1;
      return {row: index + 2, id: record.id, requestId: record.request_id || record.id, replayed: item.replayed, ...result};
    });
    return {rows, summary, replayed, created: rows.length - replayed};
  }

  function exactCount(value) {
    if (typeof value === "number" && Number.isSafeInteger(value) && value >= 0) return BigInt(value);
    if (typeof value === "string" && /^(0|[1-9]\d*)$/.test(value)) return BigInt(value);
    throw new Error("The report contains an invalid count; no rounded total has been displayed.");
  }

  function checkedCounts(counts) {
    if (!counts || typeof counts !== "object") throw new Error("The server returned an incomplete application report.");
    for (const key of Object.keys(COUNT_LABELS)) exactCount(counts[key]);
    if (exactCount(counts.current) !== exactCount(counts.accepted) + exactCount(counts.needs_review) + exactCount(counts.insufficient_evidence)
      || exactCount(counts.insufficient_evidence) !== exactCount(counts.pending) + exactCount(counts.other_insufficient)) {
      throw new Error("The report's current outcomes are inconsistent. Refresh the report.");
    }
    return {...counts};
  }

  function presentReport(report, appId) {
    if (!report || report.app_id !== appId || report.scope !== "uploaded_records" || report.population_coverage !== "unknown" || !Array.isArray(report.groups)) {
      throw new Error("The server returned an unexpected application report.");
    }
    const counts = checkedCounts(report.counts);
    // Each profile/unit/contract group remains separate. No average or rate is
    // inferred across incompatible profiles, units, or missing population data.
    const groups = report.groups.map((group) => ({...group, counts: checkedCounts(group.counts)}));
    return {...report, counts, groups};
  }

  const helpers = Object.freeze({MAX_BYTES, MAX_ROWS, STATUS_LABELS, COUNT_LABELS, selection, matchesSelection, presentPreview, presentReceipts, presentReport});
  if (typeof module === "object" && module.exports) module.exports = helpers;
  else root.RecognitionApplicationData = helpers;
})(globalThis);
