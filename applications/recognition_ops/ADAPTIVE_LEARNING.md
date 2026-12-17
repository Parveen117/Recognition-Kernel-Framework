# Learn from recorded outcomes

For predictions registered before their outcomes, use the additive
[prospective workflow](PROSPECTIVE_LEARNING.md) in service 0.6. It has its own
retained learning history and explicit schema-3 upgrade. This page describes
the historical replay workbench introduced in 0.5.

Recognition Operations 0.5 adds a learning workbench to the existing application
service. It asks: **would a correction learned from earlier outcomes have improved
the next forecast?** The original forecast remains visible beside the adaptive
estimate, including when adaptation performs worse.

The workbench uses records already retained by the service. It rebuilds a versioned
model from a verified local snapshot, produces a chronological comparison, and
previews a new input against the exact model and ledger checkpoint reviewed by
the reader. No separate training server is needed.

## Try the executable demonstration

Use Python 3.12 from the repository root. Start with the preserved application
replay, then run the new learning demonstration:

```sh
python3.12 -IB global_applications.py
mkdir -p -m 700 applications/recognition_ops/exports
python3.12 -m applications.recognition_ops learning-demo \
  --output applications/recognition_ops/exports/learning-demo.json
```

The output directory is ignored by Git. Output files use mode `0600` and existing
files are never overwritten; choose a new filename to repeat a command. The demo
creates and removes its own temporary database, without connecting to a deployed
workspace.

Fixed synthetic controls use a supplied groundwater forecast of 100 cm, learning
rate 0.2 and five prior outcomes before scoring. Each has fourteen observations
and nine scored forecasts:

| Synthetic control | Original mean absolute error | Adaptive mean absolute error | Result |
| --- | ---: | ---: | --- |
| Persistent +10 cm bias | 10 cm | 1.576109 cm | Improved |
| Original forecast already correct | 0 cm | 0 cm | Equal |
| Bias disappears after five initial observations | 0 cm | 3.233793 cm | Worse |

These rounded values are executable controls, not field data. The output retains
higher precision scores, sums, counts and individual predictions. All 42 observations
pass through the actual Store; its 46-event ledger is verified before and after
reporting. Fresh temporary identifiers differ across runs; values and scores repeat.

## Use the application interface

Start the service using the [deployment instructions](README.md#run-locally).
In **Applications**, select an application and open **Learning**. Select the saved
profile, learning rate and minimum prior history, then load the report. Groups
show original/adaptive scores, scored/warm-up counts, pending/excluded evidence,
learned state and recent prediction history.

Select a group and enter a new source forecast or warning to preview an adjusted
estimate. The server requires the reviewed ledger checkpoint and model digest.
Refresh the report if the evidence or model configuration changed. Previewing
does not register a prospective forecast, change a policy or issue an operational
command. JSON downloads preserve the server's original bytes.

### Seven contracts with a usable outcome target

| Application ID | Target | Compared scores |
| --- | --- | --- |
| `food_security.crop_forecast_error` | Supplied crop yield and later observation | Mean absolute error |
| `water.groundwater_forecast_error` | Supplied groundwater level and later observation | Mean absolute error |
| `finance.stress_forecast_error` | Supplied stress indicator and later observation | Mean absolute error |
| `environment.air_quality_error` | Supplied air-quality forecast and later observation | Mean absolute error |
| `climate.storm_outcome` | Complete storm-window outcome | Brier probability score |
| `grid.warning_outcome` | Complete outage-window outcome | Brier probability score |
| `disaster.flood_warning_outcome` | Complete flood-window outcome | Brier probability score |

The catalog explains learning eligibility for all thirty contracts. The remaining
twenty-three checks retain their deterministic arithmetic, identity, sequence or
explicit policy meaning. Their predictive extensions would first need an
independently observed target and a feature contract.

## What is learned

For numerical forecasts, an exponentially weighted average of earlier residuals
adjusts the next supplied forecast. For original forecast `p` and retained bias
`b`, the candidate is `clip(p + b)`. Once outcome `y` becomes available, the bias
updates toward `y - p` at the declared rate. Outcomes sharing an availability
timestamp contribute their mean residual as one update batch. Label counts and
update-batch counts are reported separately.

Binary warning values have separate event probabilities. They start at zero for
a negative warning and one for a positive warning, preserving the baseline at
cold start. Completed outcomes update their own warning channel. These are
probability estimates, not automatically issued warning decisions.

The rate must be greater than zero and at most one, with at most twelve decimal
places. Minimum history is an integer from zero through 1000, default five.
Binary minimum history counts prior labels in the corresponding warning channel.
It controls scoring eligibility, not a claim that five observations suffice for
deployment. State uses twelve decimal places with half-even rounding. Numerical
outputs respect the existing magnitude limit of `1e18`, with nonnegative crop
and air-quality estimates. Loss sums and sample counts are retained; score division
uses decimal precision 96.

## Keep hindsight out of the comparison

Each historical prediction uses only labels with `observed_at` **strictly earlier**
than its supplied issue timestamp. An outcome available at the same time is not
used for that prediction. Overlapping forecast windows cannot borrow a later
outcome.

Completion lineages contribute one final outcome. Pending, stale, missing or
insufficient evidence never becomes a negative label. Profile, subject, model ID,
unit and contract version remain separated. Multiple numerical forecasts for one
target within one group are rejected as ambiguous, rather than counted repeatedly.
Declare one forecast identity before reporting.

Both scores use identical eligible observations after the declared warm-up.
Positive `difference` means original loss minus adaptive loss. Reports distinguish
`improved`, `equal`, `worse` and `insufficient_data`; no winner is automatically
promoted. Choosing a rate after inspecting these scores requires a separate
untouched evaluation set before making a generalization claim.

Chronology is reconstructed from supplied records. It does not prove prospective
execution or timestamp authenticity. Source calibration, population completeness
and operational benefit require their own evidence. The next-input preview uses
the verified current snapshot and has no future target outcome.

## Local commands and HTTP interface

```sh
python3.12 -m applications.recognition_ops learning-catalog \
  --output applications/recognition_ops/exports/learning-catalog.json

python3.12 -m applications.recognition_ops learning-report \
  --db applications/recognition_ops/data/recognition.sqlite3 \
  --app-id water.groundwater_forecast_error \
  --learning-rate 0.2 --min-history 5 \
  --output applications/recognition_ops/exports/groundwater-learning.json

python3.12 -m applications.recognition_ops learning-preview --help
```

`learning-preview` requires the same application, group, learning rate and reviewed
`--expected-state-digest`, plus `--expected-count` and `--expected-head` from the
report. Use `--baseline` for the next decimal source forecast, or literal
`true`/`false` for a warning. Commands never initialize a missing database or
overwrite a file. Local commands use filesystem authority; HTTP requires the
existing deployment credentials.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/learning/catalog` | Learning eligibility for all thirty contracts |
| `GET /api/applications/{app_id}/learning-report` | Snapshot and chronological comparison; optional profile/rate/history filters |
| `POST /api/applications/{app_id}/learning-preview` | New-input estimate bound to reviewed ledger and model digests |

Preview fields are `group_id`, `baseline`, `expected_count`, `expected_head`,
`expected_state_digest`, `learning_rate` and `min_history`. Numerical inputs are
decimal strings; binary inputs are JSON booleans. These authenticated read-only
endpoints are available to reader, operator and admin roles. Reports allow at
most 10,000 retained records per application and fail rather than truncate
history. Database schema 2 is unchanged.

## Optional quantum calculator comparison

The [quantum learning adapter](QUANTUM_LEARNING.md) executes the existing pinned
calculator trainer for the three warning applications. It declares two features,
their encoding and evidence; separates chronological training and holdout batches;
and compares warm/cold starts with a classical baseline using the same features.
Initial training cost is reported separately.

This optional local experiment uses exact quantum-circuit simulation on a
conventional computer. It requires the specified calculator checkout and NumPy;
ordinary application learning does not. Missing/changed sources, resource limits
or timeouts produce `unavailable`, not a successful comparison.

## Construction and evidence boundary

This is an explicitly admitted classical learning adapter over typed records.
Its engineering carrier retains sources, policy, grouping, ordered outcomes and
complementary original/adaptive channels. UTC is an operational availability
adapter. Neither the rate nor update count is identified with the full native
lambda carrier.

For existing reconciliation `C0(e)`, the extension retains
`(C0(e), adviser(e, H, state))`. Its zero-reading projection selects the first
component, so `pi_0(C_extension(e)) = C0(e)` on the admitted evidence domain.
This compatibility follows by construction and is checked through unchanged
record/ledger tests. It does not derive a physical law, universal learning theorem
or complete native carrier. The calculator has its separate pinned circuit
semantics and limits.

See [the verification record](LEARNING_VERIFICATION.md) for executed checks,
controls and remaining validation work.
