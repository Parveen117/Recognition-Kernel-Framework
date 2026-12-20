# Global applications: from software checks to working pilots

Audit base: `016dfeda7f5711e8c06944d15e11fd6dc66600f7` (20 December 2026).
The [30 application contracts](contracts.py), [CSV/API/CLI workflows](APPLICATION_WORKFLOWS.md),
[verification history](APPLICATION_VERIFICATION.md), and [prospective learning](PROSPECTIVE_LEARNING.md)
already exist. Do not rebuild these or count synthetic replays as field evidence.

## Flagship: AI result certification and black-box assurance

The dedicated [implemented AI verification stack and scoped benchmark evidence](../../GLOBAL_APPLICATIONS.md#flagship-global-challenge-ai-result-certification-and-black-box-assurance) is the starting point, not a new proposed system. Reuse RNKE answer certificates, mathematical proof-carrying checks, elision obligations and RNKE Gate receipts. The two Recognition Operations contracts remain lightweight entry checks. The next work is independent held-out semantic evidence testing, exact proof/answer baselines, cross-model adapter integration and an external shadow-mode pilot, not rebuilding the existing service.

## Development backlog

Every row has an existing executable reconciliation operator. The next entry is
a proposed adapter or algorithm, not an already implemented prediction model.
Data sources below describe the required type of record, not acquired datasets.
A data owner must confirm permissions, scope, timestamps and independent labels.

| Challenge and contract | Next implementation | Matched baseline and independent evidence |
| --- | --- | --- |
| Climate: `climate.storm_outcome` | Ingest archived issue-time weather warnings, align complete event windows; compare calibrated and uncorrected probabilities. | Published warning probability / historical training-only frequency; independent complete observed event windows, Brier score, event-stratified errors. |
| Climate: `climate.model_spread` | Align archived ensemble grids, lead times and variables; add spread/error reliability analysis. | Conventional ensemble spread; independent station/reanalysis outcomes and predeclared excessive-disagreement labels. |
| Food supply: `food.cold_chain_excursion` | Derive excursion minutes from timestamped calibrated logger readings; bound gaps and interval ambiguity. | Existing threshold-duration monitor; independent reference logger and reviewed excursion intervals. |
| Food supply: `food.assay_batch_link` | Import batch/custody and assay records, check sample identity and missing chain links. | Existing lot-ID trace rule; independent lab/custody recheck, not food-safety certification. |
| Power grid: `grid.warning_outcome` | Use existing fixed cohort, add independently timestamped warning and complete outage imports; compare adaptive and original forecasts. | Training-only outage frequency, persistence and existing utility warning; complete independent outage/quiet records, Brier score and coverage. |
| Power grid: `grid.capacity_change` | Parse matched cycling traces and derive temperature/protocol-specific capacity change. | Ordinary same-protocol capacity loss; independent reference capacity tests and predeclared degradation labels. |
| Food security: `food_security.crop_forecast_error` | Join historical issue-time regional yield estimates with final harvest targets; spatial/seasonal holdout. | Previous-season and training-only regional statistical forecast; independent final reported yield, MAE. |
| Food security: `food_security.inventory_balance` | Reconcile dated trade, deliveries, demand and stock; add uncertainty and shortage review. | Conventional stock-flow balance; independent stock counts and shortage adjudication. |
| Healthcare: `health.report_evidence_link` | Connect deidentified report assertions to exact evidence spans; separate missing sources from unsupported meaning. | Citation lookup; independently adjudicated evidence support by qualified reviewers. No clinical decision automation. |
| Healthcare: `health.monitoring_gap` | Build monitoring timestamp adapter including device downtime, clock drift and missingness. | Conventional interval alarm; independently reviewed monitoring gaps. No diagnosis or patient treatment. |
| AI reliability: `ai.claim_source_link` | Reuse the existing RNKE answer-certification stack and assistant abstention; add independently labeled claim/source spans, entailment and frozen unseen bilingual evaluation. | Retrieval/citation-only and conventional entailment comparator; independently labeled supported/contradicted/unknown claims. |
| AI reliability: `ai.sum_reconciliation` | Parse typed calculation traces, recompute with exact arithmetic and retain failed steps. | Ordinary exact calculator; independently generated reference answers including adversarial mistakes. |
| Water: `water.groundwater_forecast_error` | Normalize well datum, timestamps and missing records; forecast levels on withheld wells/windows. | Persistence and seasonal regression; independent dated well observations, MAE. |
| Water: `water.paired_lab_difference` | Import paired measurements with method, unit, calibration and uncertainty metadata. | Existing tolerance/control chart; independently reviewed paired-lab discrepancy labels, not a drinking-water safety verdict. |
| Cybersecurity: `security.transcript_binding` | Parse standard published cryptographic test vectors; bind executable version and transcript bytes. | Standard reference implementation's known-answer checks; independent expected vector outcomes, no security proof from digest equality. |
| Cybersecurity: `security.issuer_sequence` | Verify ordered, signed issuer events, revocation and missing/duplicate/reordered records. | Ordinary signature/sequence validation; independently generated event and tamper labels. |
| Finance: `finance.duplicate_transaction_id` | Normalize pseudonymous transaction IDs and replay duplicate, retry and reversal cases. | Existing exact duplicate detection; independent reviewed genuine duplicates, no fraud claim from an ID collision. |
| Finance: `finance.stress_forecast_error` | Join archived release-vintage indicator forecasts with later outcomes; temporal split. | Persistence, moving average and training-only model; independent release-vintage observations, MAE. No trading or lending automation. |
| Natural disasters: `disaster.flood_warning_outcome` | Align archived flood warnings with gauge windows and explicit missing observation masks. | Existing warnings and training-only event rates; independent complete gauge outcomes, Brier score. No automated emergency alerts. |
| Natural disasters: `disaster.slope_displacement` | Retain repeat-survey reference frame, errors and sensor outages; compare displacement alarms. | Conventional displacement threshold; independent survey and expert-reviewed displacement labels. |
| Agriculture: `agriculture.soil_sample_link` | Join georeferenced sample records and laboratory reports; validate sample identity and custody. | Existing sample-register lookup; independently reviewed sample and field associations. |
| Agriculture: `agriculture.irrigation_excess` | Derive applied water from calibrated meters and logged schedules; evaluate water-use recommendations later. | Schedule-versus-meter audit; independent metering and expert-reviewed deviations; yield/water efficacy requires a separate trial. |
| Logistics: `logistics.delivery_delay` | Ingest original ETA snapshots and actual arrivals; retain undelivered shipments as unresolved. | Scheduled ETA and simple historical lead-time model; independent arrival timestamps and reviewed delay labels. |
| Logistics: `logistics.custody_sequence` | Parse timestamped handoff events, link signatures and verify required transitions. | Ordinary event-sequence checking; independently audited custody paths and withheld tamper cases. |
| Research: `research.product_reconciliation` | Import structured computational inputs, replay independently specified computations and compare artifacts. | Ordinary deterministic reference runner; known-answer and intentionally corrupted outputs. |
| Research: `research.calibration_link` | Check calibration validity, instrument association, uncertainty and provenance; not just registry membership. | Ordinary manifest/date checks; independent instrument records and reviewer labels. |
| Quantum: `quantum.shot_reconciliation` | Ingest circuit/run metadata and labeled bitstring counts; compare distributions separately from total counts. | Exact classical simulation on tractable circuits and ordinary shot-sum checks; held-out hardware readouts and independent count-integrity labels. |
| Quantum: `quantum.error_count_excess` | Normalize by exposure, retain repeated calibration and error observations; test error indicator across run conditions. | Standard exposure-normalized error count; independent calibration/test-run labels; no hardware advantage claim. |
| Environmental monitoring: `environment.air_quality_error` | Align archived air-quality forecasts with monitored station, measured constituent, unit and averaging interval; blocked time/station evaluation. | Persistence, seasonal and conventional statistical forecast; independent monitor observations, MAE. |
| Environmental monitoring: `environment.emissions_balance` | Join plant/period-level component and total emissions with unit and boundary checks. | Conventional mass balance; independently reviewed emissions records, no regulatory compliance claim. |

## Shared offline benchmark (first implementation)

[Field benchmark](field_benchmark.py) is an additive, read-only evaluation tool:
4 existing numerical forecast contracts use MAE, 3 warning contracts use Brier
loss, and the other 23 use independently adjudicated Boolean review decisions.
It compares supplied outputs on the **same frozen target list**. Audit decisions
use true = requires review, false = clear. A missing output or unresolved
observation is absent, not false. A registered reference or successful digest
check is not proof that the underlying source or decision is correct.

1. Before acquiring outcomes, define target, units, sampling frame, cutoff,
   available features, frozen candidate and baseline versions, source and
   observation method in a separately retained protocol document. Retain its
   SHA-256. Plan IDs must identify individual nonduplicate evaluation targets.
   Use separate plans for different units, scopes, versions or forecast horizons.
2. Create the JSON plan below. Calculate the canonical digest once, retain it
   independently and preserve the original plan. A retrospectively created
   plan is not evidence of prospective enrollment.
3. Generate candidate and baseline outputs independently using the declared
   training/holdout protocol. The tool does not fit or execute either model.
   Retain source bytes, hashes, feature-availability logs, and model versions
   outside the tool. Collect independent observation or adjudication labels.
4. Supply the three separate JSON arrays. The runner rejects duplicate and
   out-of-cohort keys, source mismatches, invalid values, plan mutation and
   late forecasts; audit outputs must be retained after the target but before
   independent label availability. Time ordering checks supplied timestamps
   only: they cannot exclude fabricated timestamps or feature leakage.
5. Analyze matched losses **and** coverage. Missing candidate/reference/outcome
   counts can overlap. A comparison verdict requires every planned target due
   and paired. Paired-subset scores are still displayed when incomplete, but no
   winner is returned. Null loss means no paired labels. The runner reports
   exact rational sums divided by pair count; no floating-point loss tolerance.
   A lower observed loss does not establish statistical significance, source
   authenticity, independent field validation or deployment fitness.

Example plan schema (synthetic; replace all placeholders and retain independently):

```json
{
  "version": "recognition-matched-benchmark-1",
  "app_id": "grid.warning_outcome",
  "data_mode": "synthetic",
  "unit": "1",
  "frozen_at": "2026-12-01T00:00:00+00:00",
  "candidate_id": "adaptive-v1",
  "baseline_id": "persistence-v1",
  "observation_id": "independent-outage-log",
  "protocol_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "targets": [{"id": "asset1-window1", "target_at": "2026-12-02T00:00:00+00:00"}]
}
```

Each candidate/baseline/observation file is an array of records with fields
`target_id`, `source_id`, `evidence_sha256`, `available_at`, `value`.
Use declared source IDs. Include a SHA-256 reference to preserved underlying
evidence (the offline scorer checks its syntax; external source-byte verification
is a separate gate). Use explicit offset timestamps. Use bounded decimal strings
for numerical values/probabilities, JSON Booleans for event observations and
audit decisions. For Brier and audit checks use unit token `1`; for MAE use the
frozen normalized unit token (e.g. `t`, `cm`, `ug_m3`). Numeric data must
already be converted and checked against the protocol.

```sh
python3.12 -m unittest applications.recognition_ops.test_field_benchmark -v
python3.12 -IB global_applications.py
python3.12 -m applications.recognition_ops.field_benchmark \
  --plan plan.json --expected-plan-sha256 PINNED_DIGEST \
  --candidate candidate.json --baseline baseline.json \
  --observations observations.json --as-of 2026-12-04T00:00:00+00:00
```

Compute a plan digest using the module's `digest` function on a parsed, validated
plan before collecting predictions. Retain the digest separately; computing it
from an edited plan just before evaluation defeats the guard. Do not publish
private observations or raw sensitive records.

## Development order and gates

- **Track A — real retrospective benchmarks:** power grid, air quality, crop
  yields, groundwater and weather; compare honest chronological holdouts against
  simple baselines. The grid cohort pilot exists; complete observation coverage
  and independent warning records still need source work. Begin with bounded
  public/authorized extracts, preserve missingness and licenses.
- **Track B — raw records to checkable evidence:** cold-chain sampling, AI
  entailment, computational reproducibility, cryptographic known-answer testing
  and quantum shot-record adapters. Build a domain-specific importer and
  independent adversarial labels for each; compare to straightforward references.
- **Track C — partner validation:** food stock/custody, labs, monitoring,
  agriculture, logistics, infrastructure and environmental inventories. Acquire
  authorized records and obtain independent domain review.
- **Track D — deployment:** shared authentication, backup/restore, external
  ledger checkpoints, error recovery, throughput/load, privacy, target-host
  operator acceptance and prospective enrollment. Existing site acceptance
  procedure remains the gate. Read-only shadow operation before any decision
  automation, and no automated clinical, financial or infrastructure control.

Promotion requires: a documented authorized dataset; reproducible raw-to-record
adapter with rejection tests; frozen matched baselines; outcome coverage and
independent observation audit; honest adverse/null results and uncertainty
analysis; domain/host acceptance. These milestones are not interchangeable.
No application is promoted to field-validated solely on passing software CI.
