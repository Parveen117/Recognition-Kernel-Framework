# Batch workflows for all thirty applications

Recognition Operations **0.4.0** extends every application in the
[thirty-contract catalog](README.md#thirty-operational-contracts) with a flat CSV
template, a server-evaluated preview, an explicit atomic import and an application
report. The service evaluates the supplied evidence using the administrator's saved
policy and registered sources. It starts with an empty private workspace.

For jobs run directly on the deployment host, use the [local operator CLI](APPLICATION_CLI.md).
It adds a reviewed-file SHA-256 check and a ledger checkpoint comparison inside the
import transaction. The browser and HTTP workflow below retain their existing
commit-time re-evaluation behavior.

## Operator workflow

1. Connect to the workspace and use **Sources & profiles** to register the source
   references and the policy appropriate to the selected application. Changing a
   threshold, unit or protocol requires a new immutable profile ID.
2. Select an application and open **CSV batch**. Download its empty CSV template.
   The application inputs are individual columns; the schema describes their types,
   bounds and missing-cell behavior. Every template is generated from the same
   catalog used by the single-record form and evaluator.
3. Add records from the authorized source system. Use pseudonymous subjects and
   stable request IDs. Keep original documents in their source system and reference
   their registered IDs in `sources_json`.
4. Select the file and run the preview. Inspect each row's status, reason codes and
   calculated metrics. A missing measurement can produce `insufficient_evidence`;
   an absent observation does not become a successful or quiet outcome.
5. Explicitly import the reviewed file. Its new records commit in one transaction.
   If a row is invalid, none of that batch's new records is retained. The final
   receipt shows the actual committed outcomes and any idempotent replays.
6. Open **Application report**, optionally choose a saved profile and UTC event-time
   interval, and inspect the current records and review counts. Download its JSON
   when a retained report is needed. Open **Records & review** for the underlying
   inputs, calculated metrics and operator review actions.

The preview uses the real evaluator and ordered history in an isolated in-memory
copy of the verified database. It leaves persistent database bytes, audit events,
record identifiers and sequence state unchanged. Rows later in the same preview
see earlier previewed rows, so sequence and duplicate checks reflect the batch's
order. The displayed audit checkpoint identifies the source snapshot.

Import evaluates again under its own transaction and server clock. Another operator
may have added a record after the preview, or an observation may have aged. The
committed result is therefore authoritative. Preview is not a reservation. An
identical request ID and payload reuses its retained result; a changed payload under
that ID is rejected. A new file, application selection or disconnected session
invalidates the browser's prior preview and import action.

## CSV columns and exact inputs

The URL fixes the application; the file has no `app_id` column. Every template starts
with these columns, followed by that application's catalog inputs:

| Column | Value |
| --- | --- |
| `request_id` | Stable unique ID for this source event. Keep the same ID when retrying the same evidence. |
| `profile_id` | Existing immutable policy ID belonging to the selected application. |
| `subject` | Pseudonymous asset, batch, field, instrument or other retained-history scope. |
| `occurred_at` | Event timestamp with `T` and an explicit UTC offset, for example `2026-12-16T13:05:00Z`. |
| `sources_json` | A JSON array containing 1–32 distinct registered source IDs. |
| `supersedes` | Existing pending record ID when adding a supported completion; otherwise empty. |

Every documented header is required except `supersedes`; column order may vary.
Unknown or duplicate headers, inconsistent row lengths and duplicate request IDs
are rejected. Use UTF-8 CSV; one leading byte-order mark is accepted. The request
limit is **1 MiB**, with **1–100 data rows**. Error row numbers count logical CSV
records, with the header as row 1, even when a quoted cell contains a newline.

| Application cell | Meaning |
| --- | --- |
| Empty nonnullable input | Omit that input; the evaluator records insufficient evidence where permitted. |
| Empty nullable input | Preserve `null`, including a still-unknown observation or arrival. |
| Boolean | Exactly `true` or `false`; an empty cell never becomes `false`. |
| Decimal | A finite decimal token, preserved as text rather than rounded through a browser number. |
| Integer | An exact integer token; decimal points, exponents and booleans are rejected. |
| Number or integer list | A correctly quoted JSON array with the types and bounds in the schema. |
| Whitespace-only cell | Invalid input; whitespace is not silently trimmed into an empty value. |

Input magnitudes are bounded at `1e18`, decimal scale at twelve places and application
lists at 64 values. JSON fractional list tokens retain their decimal text; integer
tokens retain exact integer values. For example, the transport preserves
`9007199254740993` and `0.1 + 0.2` without a binary-floating-point conversion.
The schema lists field formats, units and declared bounds. The evaluator also
enforces policy metadata and chronology requirements. The template supplies no
policy thresholds or field measurements.

### A small arithmetic onboarding example

This is a **synthetic example**. First register `sum-policy-v1` for
`ai.sum_reconciliation` with policy `{"unit":"count"}`, and register `source-1`
as a report source for subject `batch-1`. Its flat file is:

```csv
request_id,profile_id,subject,occurred_at,sources_json,supersedes,reported_total,terms,unit,calculation_id
onboarding-1,sum-policy-v1,batch-1,2026-12-15T10:00:00Z,"[""source-1""]",,0.3,"[0.1,0.2]",count,calc-1
```

Preview computes the exact total `0.3` and difference `0`. Import retains that
calculation and source reference. Repeating the same file reuses the original
record instead of adding another audit event. This example demonstrates arithmetic
reconciliation; the service does not establish that the source measurements are true.

## Reading an application report

Every report identifies its version, application, generation time, filters and
matching audit count/head. It describes **uploaded records** and explicitly reports
`population_coverage: "unknown"`. It does not infer unsubmitted assets, silent
monitoring intervals or missing population members.

| Count | Interpretation |
| --- | --- |
| `retained` | Selected current records plus all their retained superseded ancestors. |
| `current` | The latest record in each selected completion lineage. |
| `superseded` | Earlier retained records in those selected lineages. |
| `accepted` | Current records within the configured rule for their supplied evidence. |
| `needs_review` | Current records whose retained calculation flags a review condition. |
| `insufficient_evidence` | Current records that lack the evidence or comparability required for a decision. |
| `pending` | The subset of insufficient evidence waiting for an outcome or arrival. |
| `other_insufficient` | The remaining insufficient-evidence records. |
| `reviewed` / `unreviewed` | Whether the current record has an operator review. |
| `unreviewed_needs_review` | Current flagged records without an operator review. |

`accepted + needs_review + insufficient_evidence = current`. Do not add `pending`
again: it is already part of `insufficient_evidence`. Marking a review resolved
does not change the original calculation, its evidence status or its outcome.

Groups are separated by **immutable profile, unit and contract version**. Each group
includes its policy, status counts, reason counts and latest-review counts. This
avoids pooling results that use different thresholds, units or protocols.

Additional metrics are available for these application families:

| Applications | Group metrics |
| --- | --- |
| Storm, grid and flood warning outcomes | Hits, missed warnings, false warnings and correct quiet windows; evaluated denominator; pending and other-insufficient counts; retrospective/prospectively-registered counts; precision and recall as exact numerator/denominator pairs. |
| Crop, groundwater, stress-indicator and air-quality forecast errors | Evaluated count, exact absolute-error sum and maximum, and an exact rational mean in the group's unit. Missing evidence is excluded from the error denominator. |
| The other 23 contracts | Status, reason and review counts under each saved policy. Record details retain their original calculated metrics and source references. |

An undefined ratio has a zero denominator and `defined: false`; it is not displayed
as zero performance. An error mean with no evaluated records is `null`. Exact
decimal statistics and rational numerators/denominators are represented as strings
where needed to preserve precision through JSON consumers.

### Time filters and completion history

`start` is inclusive and `end` is exclusive. Both require an explicit UTC offset.
The filter selects the current leaf's `occurred_at`, after complete lineage has
been resolved. Selected ancestors remain in the retained count even when their own
timestamps fall outside the interval. An old pending record does not reappear as
current merely because its completed successor falls outside the filter.

For a power-grid field study, use the separate
[enrolled-cohort report](POWER_GRID_PILOT.md) to retain the planned population and
its missing asset/window cells. The general application report summarizes uploads;
it cannot supply that missing denominator.

## API routes

All routes require the existing bearer credential and use the same role checks,
safe diagnostics, `no-store` response policy and request limits as the service.

| Method and route | Role | Result |
| --- | --- | --- |
| `GET /api/applications/{app_id}/csv-schema` | Reader or above | Versioned columns, types, limits, blank rules and evidence boundary. |
| `GET /api/applications/{app_id}/template.csv` | Reader or above | Empty CSV template containing headers only. |
| `POST /api/applications/{app_id}/preview/csv` | Operator or admin | Row results, status summary, evaluation time and source checkpoint; no persistent write. |
| `POST /api/applications/{app_id}/import/csv` | Operator or admin | Atomic import receipt with retained records and per-item replay flags. |
| `GET /api/applications/{app_id}/report` | Reader or above | JSON report, optionally filtered by `profile_id`, `start` and `end`. |

CSV POST requests use `Content-Type: text/csv`. The existing single-record, JSON
batch, generic CSV and power-grid cohort endpoints remain available. Full retained
evidence export stays restricted to the administrator; application reports are
readable aggregate data within the same workspace.

## Operating limits and readiness

This addition uses the existing **schema 2** database and requires no new migration.
Preview supports databases up to **64 MiB** and verifies the source ledger before
evaluation. A general application report supports at most **10,000 retained records
for that application**, including superseded history, before filters. Larger
histories are rejected explicitly instead of being silently truncated; use a local
offline export for further processing. Integrity failures stop preview/report output.

Use the [deployment guide](README.md#container-deployment) and
[site acceptance procedure](SITE_ACCEPTANCE.md) for the actual host, credentials,
source access, backup recovery and expected volume. This release adds runnable
operational workflows for supplied data. Live source connectors, independent model
and sensor validation, and site-specific performance remain separate work.

The [workflow verification record](APPLICATION_VERIFICATION.md) lists the observed
software checks. The original thirty-example replay and its published digest remain
the first framework-review step.
