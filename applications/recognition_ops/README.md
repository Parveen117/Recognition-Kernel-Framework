# Recognition Operations

**Turn supplied forecasts, measurements and source records into retained decisions
that an operator can inspect.** This service extends the framework's 30 application
checks across 15 domains with authenticated ingestion, explicit policies, persistent
storage, an operator interface and deployment packaging.

The power-grid workflow illustrates the operational change: register a warning for
an asset and future window, retain it while the outcome is pending, then add the
complete outage observation without rewriting the warning. The dashboard separates
hits, missed warnings, false warnings and quiet windows. Missing observations remain
pending and never count as a quiet window.

The [power-grid pilot guide](POWER_GRID_PILOT.md) adds immutable cohort enrollment,
flat CSV imports and complete-population reports with exact denominators. Use the
[site acceptance checks](SITE_ACCEPTANCE.md) when connecting an actual host and data
source. Existing v3.3 workspaces require the documented explicit schema upgrade.

Execution evidence: [power-grid pilot verification](PILOT_VERIFICATION.md) and the
[original service verification](VERIFICATION.md).

Service **0.4.0** includes [batch workflows for all 30 applications](APPLICATION_WORKFLOWS.md):
download a contract-specific CSV template, evaluate the selected file without retaining
it, explicitly import its records, then inspect a report for the selected policy and
time interval. See the [workflow verification record](APPLICATION_VERIFICATION.md).

The new [local operator CLI](APPLICATION_CLI.md) also creates templates, previews
CSV files, imports against a reviewed file digest and ledger checkpoint, and exports
filtered application reports. These commands support repeatable operations on the
deployment host, with private output files and explicit recovery after a lost receipt.

Service **0.5.0** adds [learning from recorded outcomes](ADAPTIVE_LEARNING.md).
The Learning workspace compares original forecasts with corrections learned only
from earlier available outcomes for seven contracts. Reports show improvements,
ties, deterioration and insufficient evidence; a reviewed model can preview a new
input. The [optional quantum calculator comparison](QUANTUM_LEARNING.md) executes
the existing circuit trainer on declared binary tasks with cold/warm starts and
a same-feature classical baseline. See [learning verification](LEARNING_VERIFICATION.md).

Service **0.6.0** adds [registration before the outcome](PROSPECTIVE_LEARNING.md).
It freezes a reviewed original/adaptive prediction before a future target, retains
the later outcome, and uses earlier received outcomes for the next prediction.
The interface and local CLI support all seven learning contracts with cold starts,
separate synthetic/field histories and pending/overdue/completed reports. Existing
workspaces require the [explicit schema-3 upgrade](PROSPECTIVE_LEARNING.md#upgrade-an-existing-workspace).
See [prospective verification](PROSPECTIVE_VERIFICATION.md) for executed controls
and remaining field evidence.

The application is a **single-host evidence and reconciliation pilot**. It evaluates
forecasts and observations supplied by external systems. Upstream predictive models,
sensor accuracy, independent domain validation and site acceptance remain separate
work. “Within configured rule” describes the submitted evidence under one saved
policy; it does not certify external truth.

## Start with the preserved application replay

From the repository root:

```sh
python3.12 -c 'import sys; assert sys.version_info[:2] == (3, 12)'
python3.12 -IB global_applications.py
```

The baseline remains 30 synthetic examples, 30 reversals, 30 missing-input checks
and 90 retained transitions, using the portable IEL equation replay with commitment
`76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5`.
This operational adapter leaves that file, its fixture values, source pins and
published commitment unchanged. [Application-first guidance](../../AGENTS.md) and
the [original application inventory](../../GLOBAL_APPLICATIONS.md) still apply.

## What is implemented

| Capability | Operational behavior |
| --- | --- |
| Thirty application contracts | Named inputs, explicit units and comparability metadata; no production thresholds copied from demo fixtures. |
| Immutable policies | An administrator registers a policy ID. A changed threshold or protocol requires a new ID. Every evaluation retains its profile reference and contract version. |
| Evidence registry | Registered source IDs, kinds, optional subject association and optional SHA-256 digest. The service does not fetch submitted URLs or upload source documents. |
| Real-record ingestion | Authenticated JSON, atomic JSON batches and CSV import; 100 records per batch, with a 1 MiB request limit. |
| Application CSV workbench | Thirty catalog-derived templates with individual input columns, exact numbers, row diagnostics, an isolated server preview and explicit atomic import. |
| Application reports | Current outcomes, pending evidence and review counts for every contract; forecasts add exact error statistics and warning applications add outcome denominators. Grouping preserves policy, unit and version. |
| Local application jobs | Four CLI commands cover all 30 contracts. Import checks the reviewed CSV digest and compares the ledger checkpoint inside the write transaction; changed history requires a fresh preview. |
| Learning workspace | Seven outcome-bearing contracts compare original and adaptive predictions in availability order. Warm-up, pending evidence, learned state and adverse results remain visible. |
| Reviewed estimate preview | A new input is evaluated against a reviewed model digest and ledger checkpoint, without changing retained policies or records. |
| Registered learning predictions | Seven contracts lock reviewed forecasts before future targets, retain complete outcomes later, and learn from earlier server-received outcomes in the same declared cohort. |
| Prospective reports and recovery | Exact frozen scores, separate warm-up/pending/overdue counts, private exports and idempotent registration/outcome receipt recovery. |
| Quantum learning comparison | Optional use of the pinned circuit trainer for three warning tasks; chronological holdout, cold/warm costs, classical comparator and explicit unavailable outcomes. |
| Durable decisions | SQLite transactions retain input pairs, source references, exact calculations, reasons and server ingestion time. |
| Pending completion | Binary warning windows and deliveries receive a linked successor record. Original predictions, schedules, profiles and source references remain retained. |
| Operator review | Append acknowledgements, investigation notes and resolutions. A review does not rewrite the calculation or turn an unresolved observation into a known outcome. |
| Complete power-grid cohorts | Register the full asset/window population; retain missing, pending and scheduled cells alongside evaluated outcomes. Reports include the plan digest and a matching audit checkpoint. |
| Integrity verification | SHA-256 event sequence plus verification of the stored profile/source/record/review projections. Writes stop when stored integrity fails. |
| Deployment | Python 3.12 service, local persistent volume, non-root container, Compose configuration, health/readiness endpoints, backup/export CLI and isolated application CI. |

## Run locally

These commands create a private, empty workspace. There is no seeded production
data or usable default credential.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r applications/recognition_ops/requirements.txt
.venv/bin/python -m applications.recognition_ops init-secrets \
  --directory applications/recognition_ops/secrets

export RKF_DB_PATH="$PWD/applications/recognition_ops/data/recognition.sqlite3"
export RKF_ADMIN_TOKEN_FILE="$PWD/applications/recognition_ops/secrets/admin_token"
export RKF_OPERATOR_TOKEN_FILE="$PWD/applications/recognition_ops/secrets/operator_token"
export RKF_READER_TOKEN_FILE="$PWD/applications/recognition_ops/secrets/reader_token"
export RKF_ALLOWED_HOSTS="127.0.0.1,localhost"

.venv/bin/python -m applications.recognition_ops serve
```

Open <http://127.0.0.1:8080>. Read the appropriate credential file locally and paste
its value into **Connect to workspace**. The page keeps the token in memory; a
reload or **Lock workspace** clears that browser session. Token files and the
Compose environment file are created with mode `0600` under a `0700` directory,
and initialization refuses to overwrite them. Keep those files outside source
control. The included ignore rules also exclude local databases and exports.

Use **Sources & profiles** to register evidence references and an explicit policy.
Select an application, submit a record and inspect its result in **Records & review**.
For multiple records, use the application's **CSV batch** section and inspect the
server preview before import. The application's report can be filtered by policy and
UTC event-time interval, then downloaded as unchanged JSON. The
[workflow guide](APPLICATION_WORKFLOWS.md) explains missing cells and completion links.
All dates in the form are labeled UTC. Decimal fields are sent as strings to preserve
the entered decimal values. Choose observation booleans explicitly; a blank pending
observation is represented by `null`.

Use a current browser. Large integers display as exact text using the JSON source
token, and exports preserve the original server bytes. If the browser lacks this
precision support, it stops data-changing controls and keeps administrator access
to the unchanged export instead of silently rounding evidence.

### Container deployment

Generate the private credentials above, then run from the repository root:

```sh
docker compose -f applications/recognition_ops/compose.yml up --build -d
docker compose -f applications/recognition_ops/compose.yml ps
```

The Compose service reads the generated private `secrets/runtime.env`, mounts a named
data volume and binds port 8080 to the host's loopback interface. The image runs as
UID/GID `10001`, uses a read-only root filesystem and drops Linux capabilities.
The build context excludes local secrets, databases and exports.

For a shared deployment, configure `RKF_ALLOWED_HOSTS` with the exact public hostname
and retain the local healthcheck hosts, for example `127.0.0.1,localhost,ops.example.org`,
and place the loopback listener behind the site's HTTPS reverse proxy. Apply site
access and request-rate controls at that proxy. The service uses relative same-origin
URLs, accepts no cross-origin browser access configuration and does not trust forwarded
client headers. It has no automatic cloud hosting, DNS or paid-resource provisioning.

Use one service instance with a local disk volume. SQLite uses its rollback journal,
full syncing, foreign keys and explicit write transactions. Each write checks the
retained ledger and projections; verification cost grows with the retained history.
This configuration is intended for a bounded pilot, not a horizontally replicated
telemetry service. Size and load-test the actual record population before expanding
the deployment. A database on a network filesystem is outside this deployment contract.

## Thirty operational contracts

The authenticated `/api/catalog` response is the authoritative input and policy
schema used by the browser. `demo_case` preserves the original source order; stable
IDs avoid confusing the third example with the third introductory domain.

| # | Contract ID | Operational check |
| --- | --- | --- |
| 1 | `climate.storm_outcome` | Reconcile a warning and a complete observed window. |
| 2 | `climate.model_spread` | Compare two distinct temperature model readings under a stored spread allowance. |
| 3 | `food.cold_chain_excursion` | Compare excursion duration and temperature-band policy within the recorded observation window. |
| 4 | `food.assay_batch_link` | Verify a registered assay reference is associated with the declared batch. |
| 5 | `grid.warning_outcome` | Retain warnings, pending windows and complete outage outcomes separately. |
| 6 | `grid.capacity_change` | Compare battery capacities under a declared protocol and temperature tolerance. |
| 7 | `food_security.crop_forecast_error` | Evaluate supplied yield predictions against observations for the stated crop and season. |
| 8 | `food_security.inventory_balance` | Reconcile opening stock, deliveries and demand for a commodity and period. |
| 9 | `health.report_evidence_link` | Check availability of a registered report reference. |
| 10 | `health.monitoring_gap` | Compare the interval between supplied monitoring timestamps with an explicit policy. |
| 11 | `ai.claim_source_link` | Check registration of the cited source ID. |
| 12 | `ai.sum_reconciliation` | Recompute a supplied sum with exact decimal arithmetic. |
| 13 | `water.groundwater_forecast_error` | Compare a supplied forecast and measured level using the declared datum. |
| 14 | `water.paired_lab_difference` | Compare readings for the same analyte, method and unit. |
| 15 | `security.transcript_binding` | Compare a submitted digest with a registered fixture digest. |
| 16 | `security.issuer_sequence` | Check the next issuer sequence against accepted retained history. |
| 17 | `finance.duplicate_transaction_id` | Detect repeated transaction IDs within the same retained subject scope. |
| 18 | `finance.stress_forecast_error` | Evaluate supplied indicator predictions under a fixed scale and policy. |
| 19 | `disaster.flood_warning_outcome` | Reconcile flood warnings and complete observed windows. |
| 20 | `disaster.slope_displacement` | Compare marker positions within a declared reference frame. |
| 21 | `agriculture.soil_sample_link` | Check a registered sample's association with the field. |
| 22 | `agriculture.irrigation_excess` | Compare delivered and scheduled water volumes within the stated period. |
| 23 | `logistics.delivery_delay` | Retain a pending arrival, then calculate nonnegative delay; early delivery has zero delay. |
| 24 | `logistics.custody_sequence` | Check custody sequence against accepted retained history. |
| 25 | `research.product_reconciliation` | Recompute a supplied product with exact decimal arithmetic. |
| 26 | `research.calibration_link` | Check a calibration reference's registered instrument association. |
| 27 | `quantum.shot_reconciliation` | Reconcile nonnegative shot-bin counts and the reported total. |
| 28 | `quantum.error_count_excess` | Compare error counts only when exposure counts and protocol are comparable. |
| 29 | `environment.air_quality_error` | Evaluate a supplied forecast for the declared variable, unit and averaging period. |
| 30 | `environment.emissions_balance` | Reconcile a reported emissions inventory with its component totals. |

Source membership establishes registration, not source authenticity, claim entailment,
diagnosis or calibrated measurement accuracy. A transcript digest comparison is not
a cryptographic security evaluation. Shot arithmetic does not establish hardware
validation or quantum advantage. The catalog includes each relevant evidence boundary.

### Power-grid workflow

1. Register the warning source and an immutable `grid.warning_outcome` policy with
   `minimum_lead_seconds` and `max_observation_age_seconds` selected for the pilot.
2. Use a stable subject scope for one asset and forecasting system. Before the target
   window, submit its warning and source timestamp, the window start/end, and an
   explicit `prediction`. Set `observation` and `observed_at` to `null` and
   `observation_complete` to `false`.
3. After the complete observation window is available, register the observation
   reference. Open the pending record and choose **Add observation**. The new record
   retains the prediction, window, profile and original references, and identifies
   the prior record through `supersedes`.
4. Inspect the resulting hit, missed warning, false warning or correct quiet window.
   An incomplete or stale observation remains pending. Review notes remain separate
   from the numerical outcome.

Only one forecast lineage is admitted per application, subject and normalized UTC
window. A new request cannot replace the forecast by submitting a different warning
for the same window. Use a separately declared subject scope for a different forecast
system. A complete historical upload is marked retrospective; a completion whose
retained original was received before the window is marked prospectively registered.
This refers to server retention time, not proof of the upstream model's authenticity.

The dashboard reports the evaluated denominator and pending count. Its precision and
recall apply only to uploaded, complete windows. Include the full intended asset/window
population, including quiet windows, before interpreting field performance. Selective
incident uploads cannot establish population accuracy. Superseded pending records stay
in history and are excluded from the current-outcome count.

## API and ingestion

All `/api/*` routes require an `Authorization: Bearer …` header. The static shell,
`/healthz` and `/readyz` expose no submitted evidence. The schema is available at the
authenticated `/api/openapi.json`; no external documentation assets are loaded.

| Role | Permissions |
| --- | --- |
| `reader` | Read catalog, policies, references, records, summaries, application reports and integrity status; download empty CSV templates. |
| `operator` | Reader permissions plus preview/import records and append review actions. |
| `admin` | Operator permissions plus register policies/sources and export retained evidence. |

These are three deployment role credentials. Audit actors identify the authenticated
role, not an individually identified employee. Per-user identity, organization
separation, delegated permissions and identity-provider integration are not implemented
in this pilot. Do not share a deployment between mutually untrusted organizations.
Rotate a role by generating a new token, replacing its configured secret and restarting
the service. Previously issued tokens then fail authentication.

### A record

This is a **synthetic arithmetic onboarding example**, not field evidence. First
register `sum-policy-v1` for `ai.sum_reconciliation` with `policy: {"unit":"count"}`
and a `report` source `source-1` for subject `batch-1`.

```json
{
  "app_id": "ai.sum_reconciliation",
  "profile_id": "sum-policy-v1",
  "subject": "batch-1",
  "occurred_at": "2026-12-15T10:00:00Z",
  "sources": ["source-1"],
  "inputs": {
    "reported_total": "0.3",
    "terms": ["0.1", "0.2"],
    "unit": "count",
    "calculation_id": "calc-1"
  }
}
```

Send it to `POST /api/records` with a unique `Idempotency-Key` header. New evidence
returns `201`; an identical retry returns `200` and `replayed: true`. Reusing the
key for changed evidence returns `409`. Identical retries return the retained result,
not a fresh evaluation under a later clock. Unknown fields, malformed types and
nonfinite values fail validation. Missing application inputs or incompatible evidence
can be retained as `insufficient_evidence`, with a reason; they are never counted as
within the configured rule.

Request bodies have a ten-second total arrival deadline as well as the byte limit.
All input magnitudes are bounded at `1e18`; decimal inputs permit up to twelve decimal
places and lists up to 64 values. Use decimal strings for exact decimal intent. JSON
integers are required for counters; booleans do not substitute for numbers. Units,
protocols, variables and other comparison metadata must match the selected policy.
UTC offset timestamps are required; future observations and reversed chronology are
rejected. Forecast issue times and complete observation windows have explicit rules.

`POST /api/batch` accepts:

```json
{"items":[{"request_id":"unique-source-event-id","payload":{"app_id":"..."}}]}
```

`payload` is the complete record envelope shown above, not the shortened illustrative
object here. A batch contains 1–100 records and commits atomically. If one record is
malformed, none of that batch's new records is retained. Each item's stable request
ID supports a safe retry of the entire batch. New sources and profiles must be
registered before the batch.

`POST /api/import/csv` uses UTF-8 `text/csv` with these columns:

```text
request_id,app_id,profile_id,subject,occurred_at,sources_json,inputs_json,supersedes
```

`supersedes` is optional; the other columns are required. Encode the source list and
named inputs as JSON inside correctly quoted CSV cells. CSV uses the same validation,
atomicity and idempotency rules as JSON. The interface previews row counts before an
explicit import. Exports use JSON, avoiding spreadsheet formula interpretation.

The [application-specific CSV routes](APPLICATION_WORKFLOWS.md#api-routes) expose
individual columns for every input. Their preview runs the real contract against an
isolated snapshot and includes each row's outcome. This preview leaves the persistent
database unchanged; import evaluates again with its current clock and history.

## Integrity, backup and recovery

Every mutation appends one event containing the immutable entity, authenticated role,
server timestamp, previous hash and new hash. Verification checks event ordering and
hashes, then compares every profile, source, evaluation, review and source link with
the audited content. It also checks stored payload digests and foreign-key consistency.

This is a local application audit implementation. It is separate from both the frozen
portable equation replay and the canonical IEL engine. It supplies no signature,
trusted timestamp, distributed consensus or external source-truth guarantee. A party
able to replace the entire database and every local copy can create a different
consistent history. Retain the event count and head hash in an independently controlled
location to detect complete replacement or truncation.

```sh
.venv/bin/python -m applications.recognition_ops verify \
  --db /absolute/private/path/recognition.sqlite3

.venv/bin/python -m applications.recognition_ops verify \
  --db /absolute/private/path/recognition.sqlite3 \
  --expected-count 123 --expected-head YOUR_RETAINED_64_CHARACTER_HASH

.venv/bin/python -m applications.recognition_ops backup \
  --db /absolute/private/path/recognition.sqlite3 \
  --output /absolute/private/backups/recognition-backup.sqlite3

.venv/bin/python -m applications.recognition_ops export \
  --db /absolute/private/path/recognition.sqlite3 \
  --output /absolute/private/exports/recognition-evidence.json
```

The CLI uses SQLite's backup API for a consistent snapshot and refuses to overwrite a
backup/export destination. Create private destination directories first. Online export
is limited to 10,000 events; use the local CLI for larger retained histories. Neither
export format contains configured authentication tokens.

For recovery, stop ingestion, keep the current database for investigation, verify the
candidate backup against its independently retained checkpoint, and place the verified
copy on the service's local volume with appropriate ownership and mode `0600`.
Restart and check readiness, audit status and representative records before resuming
ingestion. Practice this process on a separate test workspace before relying on it.
Schema 3 refuses unknown database schemas. A schema-1 or schema-2 workspace requires the explicit
backed-up [migration command](PROSPECTIVE_LEARNING.md#upgrade-an-existing-workspace);
the service never silently migrates or discards an older database.

## Privacy and evidence boundaries

Use pseudonymous subjects and source-record references. Keep original clinical,
commercial, credential and infrastructure documents in their authorized systems.
The service stores the submitted values and review notes, so apply the deployment's
retention and access policy to its database, backups and exports. No evidence data is
sent to an external service. Source references are recorded as text and never fetched.
The app disables access logging and does not print credentials or request payloads.

UI text is rendered as text, with a same-origin content policy and no third-party
assets. Role tokens are never stored in browser persistence or URLs. Full retained-evidence
export remains an explicit administrator action. There is no automatic notification, clinical
decision, grid command, financial transaction or destructive correction endpoint.

The operational carrier here is the typed evidence record: compared inputs, scope,
policy, source references and ordered retained events. UTC is an explicitly admitted
operational clock adapter. This software does not identify timestamps with native
time or derive the full lambda carrier, physical constants or domain dynamics from
the reconciliation rules. The [canonical operator engine](../../operator_foundation/README.md),
[claim boundary](../../CLAIM_BOUNDARY.md) and existing research/source gates remain
unchanged. Common offsets and jointly wrong source readings remain blind spots of
pairwise agreement; independent reference measurements are still needed.

## Verification and release

```sh
.venv/bin/python -m pip install -r applications/recognition_ops/requirements-test.txt
.venv/bin/python -m unittest discover -s applications/recognition_ops -t . -p 'test_*.py' -v
node --check applications/recognition_ops/static/app.js
node --check applications/recognition_ops/static/application-data.js
node --check applications/recognition_ops/static/learning-data.js
node --check applications/recognition_ops/static/prospective-data.js
node --test applications/recognition_ops/test_frontend.cjs applications/recognition_ops/test_pilot_frontend.cjs applications/recognition_ops/test_application_frontend.cjs applications/recognition_ops/test_learning_frontend.cjs applications/recognition_ops/test_prospective_frontend.cjs
docker build -f applications/recognition_ops/Dockerfile -t recognition-ops:ci .
python3.12 -m applications.recognition_ops.container_smoke --image recognition-ops:ci
```

The focused suite covers the 30 contract inputs, boundary and adversarial cases,
pending/completion semantics, server-held ordering and reference checks, atomicity,
idempotency, concurrent writes, retained integrity, authentication and HTTP ingestion.
The container smoke check uses generated disposable evidence, checks the non-root
runtime and verifies that a record and checkpoint survive a container restart.
It reports an unavailable Docker runtime as unrun, not as a pass.
Browser data-helper regressions use Node 24.24.0 and check exact large integers,
unaltered export bytes and unchanged forecast/schedule fields during completion.

[Application CI](../../.github/workflows/recognition-operations.yml) runs these gates
independently of the existing research campaigns. The repository's public-release
audit, privacy rules and claim safeguards remain in force. Historical releases,
theorems and archive receipts are not regenerated by this application extension.

Implementation references: [Python 3.12 SQLite transactions and backup](https://docs.python.org/3.12/library/sqlite3.html),
[FastAPI deployment containers](https://fastapi.tiangolo.com/deployment/docker/), and
[FastAPI constant-time credential comparison](https://fastapi.tiangolo.com/advanced/security/http-basic-auth/).
