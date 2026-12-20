# Power-grid pilot: a fixed population of observation windows

Register the assets, forecasting system, observation window and event definition
before evaluating performance. Recognition Operations retains this plan and reports
every planned asset/window, including the ones for which no record has arrived.
This is a deployable evaluation workflow for supplied warnings and observations.
The upstream warning model and the independent outage source remain external systems.

For a separate retrospective load-demand correction experiment against archived operator forecasts, see [real-data benchmark and certificate](POWER_GRID_REAL_BENCHMARK.md). That experiment does not establish outage prediction.

## Prepare a pilot

1. Complete the [original application replay](../../GLOBAL_APPLICATIONS.md#first-experiment).
2. Start a private workspace using the [deployment guide](README.md#container-deployment).
3. Register one `forecast` source and a distinct `observation`, `sensor` or `report`
   source. A registered ID is a retained reference; registration does not authenticate
   the upstream system or establish measurement truth.
4. Save a `grid.warning_outcome` profile with the pilot's minimum warning lead and
   maximum observation age. Choose these from the operational protocol.
5. Open **Power grid pilots**, select the profile and sources, and register a plan.
   Give each subject a stable pseudonymous asset/forecasting-system ID. A changed
   forecasting system should have a separate subject scope.

A plan records:

| Field | Meaning |
| --- | --- |
| `id`, `name` | Stable plan identity and display name. |
| `profile_id` | The immutable warning policy used for this cohort. |
| `subjects` | Distinct asset/forecasting-system IDs. |
| `window_start`, `window_end` | Overall interval with explicit timezone offsets. |
| `window_seconds` | Integer duration of each contiguous window. It must divide the overall interval exactly. |
| `data_mode` | `synthetic` or `field`, explicitly declared by the operator. This declaration is not independent validation. |
| `event_definition` | The precise outage criterion and scope. An omitted row is never an event label. |
| `forecast_source_id`, `observation_source_id` | Distinct, registered references for the two evidence streams. |

The cohort is the Cartesian product of all subjects and all contiguous windows.
The service normalizes equivalent timezone offsets, rejects duplicate subjects,
and limits a plan to 100 subjects and 2,000 cells. Larger pilots need separately
declared cohorts and a reviewed aggregation procedure. A plan cannot be edited;
a changed population, policy or source requires a new plan ID.

The server retains the plan's creation time and digest. Enrollment before the
first window is labeled separately from retrospective enrollment. These times
describe server retention, not a trusted external clock or source authenticity.

## Import the real records

The pilot-specific CSV endpoint is:

```text
POST /api/pilots/{pilot_id}/import/csv
Content-Type: text/csv
```

Use an authenticated operator or administrator session. The interface previews
row counts and missing observations before an explicit import. The API accepts
1–100 rows per atomic request, with the existing 1 MiB body limit. It binds the
application, profile and primary source IDs to the saved plan.

Required CSV columns:

```csv
request_id,subject,occurred_at,forecast_window_start,forecast_window_end,warning_issued_at,prediction,observation,observed_at,observation_complete
```

Optional columns: `supersedes`, `sources_json`.

- `request_id` identifies the source event and stays the same on a retry. Changed
  content under the same ID is rejected.
- `prediction` must be the literal `true` or `false`. A missing warning row or
  empty prediction is not converted to a negative forecast.
- `observation` is `true`, `false`, or blank for unknown. `observed_at` is blank
  until the observation is available. `observation_complete` is explicitly
  `true` or `false`.
- All timestamps require an explicit UTC offset. A complete outcome must cover
  the entire window. Partial or stale observations remain unresolved under the
  existing contract.
- `sources_json`, when supplied, is a JSON list of additional registered source
  IDs. Use it to preserve every reference already attached to a pending record.
- A row outside the saved subject/window population is rejected. An invalid row
  rolls back all new records in that batch. Missing rows are left missing.

For a pending warning, submit its unchanged prediction and window with a blank
observation and `observation_complete=false`. When the complete observation arrives,
submit a new request ID with `supersedes` pointing to the pending record. Preserve
the original prediction, window, warning timestamp and source references exactly.
Only the permitted observation fields and the later record timestamp can advance.
The original record remains inspectable.

## Interpret the complete-cohort report

`GET /api/pilots/{pilot_id}/report` returns a report from one verified database
snapshot, including the plan digest and the audit event count/head. Reader roles
can inspect it and download the unchanged JSON bytes. The local CLI can export it:

```sh
python3.12 -m applications.recognition_ops pilot-report \
  --db /absolute/private/path/recognition.sqlite3 \
  --pilot-id YOUR_PILOT_ID \
  --output /absolute/private/exports/grid-pilot-report.json
```

Add `--expected-count` and `--expected-head` when verifying the report against an
independently retained audit checkpoint. Both checks apply to the same snapshot
used for its complete-cohort counts.

| Report category | Interpretation |
| --- | --- |
| Planned | Every asset/window in the immutable cohort. |
| Due | Planned windows whose end is at or before report time. |
| Missing | Due windows with no retained forecast record. |
| Scheduled | Future windows for which no record has arrived. |
| Pending | A retained record whose outcome remains unresolved; each cell also records whether its window is due. |
| Evaluated | Due windows with admissible, complete evidence under the saved profile and required sources. |
| Policy/source mismatch or conflict | Retained data that cannot enter this plan's evaluated denominator. |

Evaluated outcomes are separated into `hit`, `missed_warning`, `false_warning`
and `correct_quiet`. The report preserves exact numerators and denominators:

- **Due-window coverage:** evaluated / due.
- **Precision:** hits / (hits + false warnings).
- **Recall:** hits / (hits + missed warnings).

Undefined ratios have a null value. Displayed decimal ratios are rounded, with
exact counts retained. Precision and recall describe only evaluated cells; missing
and unresolved windows remain visible in the full cohort. They do not establish
population performance when coverage is incomplete. UI table filters do not alter
the report totals.

Prospectively retained warnings and retrospective uploads are counted separately.
The report also distinguishes a cohort registered before its start from a later
selected population. A complete-coverage flag describes the retained data; the
source-truth and field-validation gates remain explicitly unestablished.

## Upgrade an existing v3.3 workspace

Fresh workspaces use schema 2. Existing schema-1 databases require an explicit
upgrade; starting the new service does not silently alter an old database.

1. Stop the old service and ingestion. Retain its audit count/head independently.
2. Create a private destination directory for a new backup.
3. Run the explicit migration, supplying the old checkpoint when available:

```sh
python3.12 -m applications.recognition_ops migrate \
  --db /absolute/private/path/recognition.sqlite3 \
  --backup /absolute/private/backups/before-grid-pilots.sqlite3 \
  --expected-version 1 \
  --expected-count YOUR_RETAINED_COUNT \
  --expected-head YOUR_RETAINED_64_CHARACTER_HASH
```

The current service migration verifies the old evidence, creates an exclusive
backup, adds pilot and prospective storage, and verifies schema 3. For a
schema-2 workspace use the [prospective upgrade guide](PROSPECTIVE_LEARNING.md#upgrade-an-existing-workspace)
with `--expected-version 2`. Historical audit events and
their count/head remain unchanged. An existing backup path, unsupported schema
or failed integrity/checkpoint test stops the upgrade. Restart the new service
only after migration succeeds. The old software does not support schema 3;
rollback uses the preserved schema-1 backup in a separate workspace.

## Site and data acceptance

Use the [site acceptance guide](SITE_ACCEPTANCE.md) to check the selected host,
HTTPS/access configuration, backup recovery and data provenance. A test container
is not a provisioned public service. No customer or infrastructure dataset is
bundled with this application.

A public incident list alone cannot establish the quiet-window population.
Declare observation coverage independently, retain collection gaps, and use a
separately recorded warning feed. The application will not synthesize forecasts,
fill absent records with zero, or promote retrospective imports to prospective
performance evidence.
