# Local application jobs

Recognition Operations **0.4.0** adds four local commands for every contract in the
[30-application catalog](README.md#thirty-operational-contracts). An operator can
generate a template, preview an authorized CSV batch, explicitly import the reviewed
bytes against the reviewed ledger state, and retain a filtered report. The commands
use the same contracts, exact arithmetic and storage as the web service.

## Before running a job

Run from the repository root under **Python 3.12**, with the operational dependencies
installed. Start the service and register the appropriate immutable policy and
source references using the [setup guide](README.md#run-locally). These commands
never invent policies, measurements or source registrations. Except for template
generation, they require an existing deployment database.

The CLI is a trusted local maintenance interface: access comes from the operating
system account's access to the database. It does not take an HTTP role token. Run it
as the deployment operator, protect the database and output directories, and use the
authenticated web/API interface for remote users. Imported audit events identify
the actor role as `operator`; this is not an individual-user identity service.

Prepare an output directory outside tracked source:

```sh
mkdir -p applications/recognition_ops/exports
chmod 700 applications/recognition_ops/exports
```

Every output is created with mode `0600`. Existing files are never overwritten.
Choose a new output filename for each preview, receipt and report. Output paths
must be separate from the database and its SQLite journal, WAL and shared-memory
files; the commands reject those storage destinations. Input CSV files
must be regular files, UTF-8, no larger than **1 MiB**, and contain **1–100 data rows**.
The [CSV rules](APPLICATION_WORKFLOWS.md#csv-columns-and-exact-inputs), including
explicit missing evidence and stable request IDs, apply unchanged.

## Four commands

| Command | Result | Database effect |
| --- | --- | --- |
| `application-template` | Empty application-specific CSV header. | No database required. |
| `application-preview` | Row decisions, summary, input digest and verified source checkpoint. | Reads an isolated snapshot; retains no evidence. |
| `application-import` | Actual retained records, replay indicators and exact before/after checkpoints. | One guarded transaction for the entire batch. |
| `application-report` | Current outcomes, retained lineage, review counts and application-family metrics. | One verified read snapshot. |

### 1. Generate a template

```sh
python3.12 -m applications.recognition_ops application-template \
  --app-id ai.sum_reconciliation \
  --output applications/recognition_ops/exports/sum-template.csv
```

Choose any registered application ID. The empty template contains no example
thresholds or measurements. Populate a separate CSV with authorized records and
registered profile/source IDs. The workflow guide includes an explicitly synthetic
[arithmetic onboarding example](APPLICATION_WORKFLOWS.md#a-small-arithmetic-onboarding-example).

### 2. Preview the batch

With `RKF_DB_PATH` set as in the deployment guide, and `batch.csv` containing the
records to inspect:

```sh
python3.12 -m applications.recognition_ops application-preview \
  --db "$RKF_DB_PATH" --app-id ai.sum_reconciliation \
  --csv applications/recognition_ops/exports/batch.csv \
  --output applications/recognition_ops/exports/preview.json
```

Inspect the private JSON file. `rows` contains the decisions, reason codes and exact
metrics; `summary` counts the three evidence statuses. `input` records the original
file's `sha256`, `bytes` and `rows`. `checkpoint` records the verified database's
audit `count` and `head`. The digest covers the original bytes, including line
endings and any permitted UTF-8 byte-order mark.

Preview does not reserve request IDs or freeze the clock. Within a preview, later
rows see earlier rows in the same file. The existing **64 MiB database preview
limit** applies.

### 3. Import the reviewed file

Replace the three placeholders below with `input.sha256`, `checkpoint.count` and
`checkpoint.head` from the preview you reviewed. Keep the CSV and application ID
the same:

```sh
python3.12 -m applications.recognition_ops application-import \
  --db "$RKF_DB_PATH" --app-id ai.sum_reconciliation \
  --csv applications/recognition_ops/exports/batch.csv \
  --expected-sha256 SHA256_FROM_PREVIEW \
  --expected-count COUNT_FROM_PREVIEW \
  --expected-head HEAD_FROM_PREVIEW \
  --output applications/recognition_ops/exports/import-receipt.json
```

The import command checks the file digest before writing evidence. It compares both
checkpoint fields **inside the same write transaction** that evaluates and inserts
the batch. A concurrent record, policy, source or review changes the ledger and
causes the import to stop. Review a fresh preview before retrying. If two processes
try different imports from the same checkpoint, only one can commit.

The evaluator uses the current clock. An observation can become stale between
preview and import even if the ledger did not change; the receipt's retained result
is authoritative. The digest and checkpoint checks do not establish source truth or
act as a cryptographic approval signature.

An invalid later row rolls back all new records in the batch. A successfully stored
row may still have status `needs_review` or `insufficient_evidence`; retaining an
explicit unresolved outcome is part of the evidence workflow. The command does not
silently convert that status into acceptance.

### 4. Retain a report

```sh
python3.12 -m applications.recognition_ops application-report \
  --db "$RKF_DB_PATH" --app-id ai.sum_reconciliation \
  --profile-id sum-policy-v1 \
  --start 2026-12-15T00:00:00Z --end 2026-12-17T00:00:00Z \
  --output applications/recognition_ops/exports/report.json
```

Policy and time filters are optional. `start` is inclusive and `end` is exclusive;
both require explicit UTC offsets. Filtering follows completion-lineage resolution,
so old pending records do not reappear as current outcomes. Reports keep policy,
unit and contract version separate. The **10,000 retained application-record limit**
applies before filters. Scope remains `uploaded_records` with unknown population
coverage; the separate [power-grid cohort workflow](POWER_GRID_PILOT.md) supplies a
planned population denominator.

## Retry and receipt recovery

Keep the original request IDs when retrying the same evidence. After a successful
import, its old preview checkpoint is stale. Run a new preview; it will identify
the existing rows as replays. Importing again against that fresh checkpoint returns
the same retained records without appending duplicate audit events.

The command reserves its private output before attempting a mutation. An existing
or unavailable output path therefore prevents the import. Database commit and
filesystem receipt writing are separate operations: a disk or process failure
after commit can leave a missing or incomplete receipt. Do not assume that an
absent receipt means no records were stored. Inspect the ledger, then recover with
a fresh preview, the unchanged CSV and its same request IDs. Use a new receipt path.

| Exit status | Operator meaning |
| --- | --- |
| `0` | The requested output was written. Inspect its evidence statuses separately. |
| `2` | Input, output reservation, checkpoint or storage validation failed. Read the safe diagnostic and resolve the stated issue. |
| `3` | Evidence may be retained but receipt delivery failed; perform the recovery procedure above. |

Console output contains a short status rather than submitted evidence or credentials.
Keep the JSON outputs private. These commands can be invoked by a site's job runner;
the software does not install a scheduler or authorize an unattended import policy.

## Evidence and deployment scope

See the [verification record](APPLICATION_VERIFICATION.md) for checks actually run.
The database stays at schema `2`, and the evaluation contract stays at
`recognition-ops-1`. This addition extends repeatable application operation; sensor
accuracy, predictive performance and target-host acceptance still require their
own authorized data and evaluation.
