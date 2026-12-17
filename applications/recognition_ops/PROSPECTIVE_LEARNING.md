# Register a prediction before its outcome

Recognition Operations **0.6.0** adds a prospective learning workflow for the
seven supported forecast and warning contracts. An operator previews an estimate,
registers the original and adaptive values before the target time, and records
the complete outcome later. Subsequent estimates learn from outcomes already
received by the service. Earlier predictions and their scores remain fixed.

The [historical learning workbench](ADAPTIVE_LEARNING.md) remains available.
This new workflow starts with an empty prospective history and learns only from
its own registered/completed records. It can therefore start without importing
a historical dataset. Synthetic and field modes have separate learning histories.

## Operator workflow

1. Register a saved application policy and distinct forecast/observation source
   references using **Sources & profiles**. Choose actual domain units, lead
   times and observation requirements from the pilot protocol.
2. Open the application's **Learning** workspace and its prospective section.
   Select the profile, subject, evidence mode and sources. Numeric applications
   also need the source model ID. Enter the source forecast or warning and a
   future target/window. Fix the learning rate and minimum history before scoring.
3. Preview the proposed original/adaptive pair. Review the prior-outcome count,
   values and settings, then register it. The service supplies the issue time
   inside the write transaction and binds the accepted model and ledger snapshot.
4. After the target or complete window has passed, record the actual outcome,
   its availability time and the previously selected observation source.
5. Read the registered-forecast report. It retains unresolved and overdue
   forecasts, warm-up rows and comparable original/adaptive scores. A later
   forecast can use the newly received outcome without changing an earlier one.

Only operator/admin roles can register or complete forecasts. Reader roles can
preview, inspect and export. An estimate is advisory; the service does not issue
grid commands, publish weather warnings, execute financial transactions or
promote a learned model into an external operational system.

## Supported targets

| Application | Required target | Outcome |
| --- | --- | --- |
| `food_security.crop_forecast_error` | `target_at` | Yield in the saved policy unit |
| `water.groundwater_forecast_error` | `target_at` | Water level in the saved policy datum/unit |
| `finance.stress_forecast_error` | `target_at` | The saved stress indicator/scale |
| `environment.air_quality_error` | `target_at` | The saved variable and averaging convention |
| `climate.storm_outcome` | `window_start`, `window_end` | Complete-window event/no-event |
| `grid.warning_outcome` | `window_start`, `window_end` | Complete-window outage/no-outage |
| `disaster.flood_warning_outcome` | `window_start`, `window_end` | Complete-window event/no-event |

For numerical targets, the observation protocol must explain what the target
instant represents, including any averaging interval. For warning tasks, the
window must start in the future with the policy's minimum lead. A complete
outcome must be available at or after the window end. The server refuses future,
premature and policy-stale observations. Missing evidence remains unresolved.

## What is retained and learned

Registration freezes the source baseline, adaptive estimate, prior-outcome count,
model state digest, learning settings, source references, group identity and
training ledger checkpoint. The target identity is unique within its scope.
Equal request IDs and equal content recover the original receipt; a changed
request under the same ID is rejected. A new request cannot use a stale reviewed
checkpoint or a different model configuration.

Numerical learning adjusts a source forecast by an exponentially weighted average
of earlier residuals. Warning learning updates separate event probabilities for
the original true/false warning channels. Both retain the existing bounded decimal
semantics. These are classical learning adapters over retained evidence.

The effective availability of a training outcome includes its **server receipt
time** as well as the submitted observation availability. A label must be available
strictly before the new issue time. Backdating a submitted availability field
cannot teach an earlier prediction something the service received later. Equal
availability times are processed together; a backward server clock is rejected.

Training and scoring preserve application, policy, subject, source model, units,
data mode, both source channels and the declared learning configuration. A group
cannot switch data modes; use a distinct subject or profile for a different mode.
The prospective state does
not borrow unclassified records from the historical workbench. The `field` label
is an operator declaration; it does not authenticate an observation or validate
measurement accuracy.

Every completed registered prediction exposes its original/adaptive losses.
Aggregate scored rows are selected by the minimum-history rule frozen at issue
time. A poor result remains in the same cohort. Reports use MAE for numerical
forecasts and Brier loss for warning probabilities, with exact sums and counts.
Different units, modes and configurations are not combined into one score.

Report counts cover **registered forecasts**. They cannot identify an expected
forecast that was never registered. For fixed power-grid populations, retain the
separate [pilot enrollment/report](POWER_GRID_PILOT.md) as well. Field benefit
requires independently specified coverage, observations and operational criteria.

## HTTP interface

| Endpoint | Behavior |
| --- | --- |
| `POST /api/applications/{app_id}/prospective-preview` | Read-only estimate and normalized proposal, checkpoint and state digest |
| `POST /api/applications/{app_id}/predictions` | Retain the reviewed prediction; operator/admin and `Idempotency-Key` required |
| `POST /api/predictions/{prediction_id}/outcome` | Retain one complete outcome; operator/admin and `Idempotency-Key` required |
| `GET /api/applications/{app_id}/prospective-report` | Report all registered forecasts, with optional `profile_id` and `data_mode` filters |

A numeric preview proposal has this shape; replace the example source/profile
identifiers and target with the actual future protocol values:

```json
{
  "profile_id": "well-policy",
  "subject": "well-01",
  "model_id": "source-model-v1",
  "data_mode": "field",
  "learning_rate": "0.2",
  "min_history": 5,
  "baseline": "100",
  "target_at": "2030-01-01T12:00:00Z",
  "forecast_source_id": "forecast-stream",
  "observation_source_id": "observation-stream"
}
```

The target above is an illustrative placeholder, not a deployment schedule or
real forecast. Binary proposals use a JSON boolean `baseline`, omit `model_id`
and `target_at`, and supply `window_start` and `window_end` instead.

Registration uses the returned `proposal`, adding `expected_count`,
`expected_head`, `expected_state_digest` and `expected_preview_digest` from the
reviewed preview. The last digest also binds the baseline and target inputs. The
response retains the prediction and resulting checkpoint. An outcome request
contains `observation` (decimal string or JSON boolean), `observed_at` and
`source_id`. It must use the observation source fixed at registration.

Use explicit timezone offsets. Decimal values are strings throughout; numeric
JSON values and coercions from text to event booleans are rejected. A changed
ledger or model needs a new preview. For an uncertain network response, retry
the same body and request ID before creating a different prediction.

## Private local commands

The CLI uses the same storage operations with local filesystem authority. It
never creates a missing application database, fetches a source reference or
prints the submitted evidence. Inputs must be bounded regular JSON files;
duplicate keys and nonfinite JSON values are rejected.

```sh
python3.12 -m applications.recognition_ops prospective-preview \
  --db /absolute/private/recognition.sqlite3 --app-id water.groundwater_forecast_error \
  --input /absolute/private/proposal.json --output /absolute/private/preview.json

python3.12 -m applications.recognition_ops prospective-register \
  --db /absolute/private/recognition.sqlite3 --app-id water.groundwater_forecast_error \
  --input /absolute/private/reviewed-registration.json \
  --request-id forecast-001 --output /absolute/private/registration-receipt.json

python3.12 -m applications.recognition_ops prospective-outcome \
  --db /absolute/private/recognition.sqlite3 --prediction-id RETAINED_PREDICTION_ID \
  --input /absolute/private/outcome.json \
  --request-id outcome-001 --output /absolute/private/outcome-receipt.json

python3.12 -m applications.recognition_ops prospective-report \
  --db /absolute/private/recognition.sqlite3 --app-id water.groundwater_forecast_error \
  --data-mode field --output /absolute/private/registered-forecast-report.json
```

Output files use mode `0600` and existing files are never overwritten. A mutation
reserves its receipt path before committing. If saving the receipt fails after
commit, exit code 3 explains how to retry the same body/key into a new output
path; the retained prediction or outcome is recovered without duplication.

A workspace is limited to **1,000 registered predictions**. Verification replays
each retained model against its earlier ledger prefix, so this release is a
bounded single-host pilot. At the limit, new registrations stop explicitly;
outcome completion, reporting and export remain available without truncation.

## Executable synthetic demonstration

```sh
python3.12 -m applications.recognition_ops prospective-demo \
  --output /absolute/private/prospective-demo.json
```

The demonstration uses a private temporary database and an explicitly injected
synthetic clock. It registers predictions, later records 42 invented groundwater
outcomes, and leaves two forecasts unresolved. Persistent bias, an already-correct
source and disappearing bias are separate controls with the same predeclared rate
and warm-up. One unresolved forecast becomes overdue without becoming a zero
observation. The report verifies the ledger and leaves its checkpoint unchanged.
This demonstrates software behavior; it is not a field trial or external time
attestation. See the [verification record](PROSPECTIVE_VERIFICATION.md).

## Upgrade an existing workspace

Version 0.6 uses **database schema 3**. Existing schema-1 and schema-2 databases
require an explicit verified-backup migration. Stop the older service before
migration; preserve an independently retained count/head checkpoint and choose
a new backup destination. For a schema-2 workspace:

```sh
python3.12 -m applications.recognition_ops migrate \
  --db /absolute/private/recognition.sqlite3 \
  --backup /absolute/private/backups/before-prospective.sqlite3 \
  --expected-version 2 \
  --expected-count YOUR_RETAINED_COUNT \
  --expected-head YOUR_RETAINED_64_CHARACTER_HASH
```

Use `--expected-version 1` for a schema-1 workspace. The migration verifies and
backs up that exact older schema, adds missing storage, then verifies the same
audit count/head in schema 3. It does not append, rewrite or rehash historical
events. Unknown schemas, an existing backup or a failed verification stop the
operation. The service never upgrades a database silently. To roll back software,
use the preserved compatible backup in a separate workspace, retaining new
evidence for reconciliation.

## Scope of the evidence

The carrier here is an ordered prediction/outcome pair with source references,
policy, fixed original/adaptive channels and retained model state. Forgetting
the adaptive channel recovers the original registered baseline and its outcome.
UTC is an operational adapter under a trusted-host clock assumption. This stage
does not identify clock time with the full native lambda carrier or derive the
physical dynamics of the application domains.

Local hash-linked receipts need an independently retained checkpoint to detect
a complete rewrite or truncation. Host-clock honesty, source authenticity,
coverage, instrument calibration, prospective field performance and site
acceptance remain separate evidence obligations. The optional quantum comparison
remains the bounded offline experiment described in [its own guide](QUANTUM_LEARNING.md).
