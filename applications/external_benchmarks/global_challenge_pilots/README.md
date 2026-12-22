# Global challenge pilots — archived evidence and deployment gates

**21 December 2026 | 30 operational contracts, 15 domains, 5 pinned real-data archives, 8 evaluated series.** The existing [Recognition Operations](../../recognition_ops/README.md) single-host application suite already covers all 30 contracts. This increment adds an offline, standard-library comparative forecasting adapter, exact replay certificates, full-cohort export and an [application-by-application evidence matrix](application_matrix.tsv). It is not a new production deployment or validation of all 30 applications.

**[Complementary history in the contextual learner](MEMORY_LEARNING.md)** extends the eight-expert benchmark to eleven experts. In four retrospective comparisons, loss fell by 5.43–15.49% relative to the original online learner. Matched conditional EWMA predictions coincide, and a single selected Seattle expert still does better. [Framework citations](../FRAMEWORK_APPLICATION_CITATIONS.md).

**Next research stage:** [Recognition Self-Learning Programme](SELF_LEARNING.md) learns conditional forecast reliability from retained outcomes, trains and restores checkpoints, and evaluates on two additional real-data archives. The strongest new result is Germany daily electricity demand; the full learning curve, comparisons and trained certificate are available there. This original five-archive benchmark is preserved unchanged.

**New complementary-memory applications (22 December 2026):** [real-data weather, power and exact quantum recognition](DISCOVERED_FOUNDATIONS_APPLICATIONS.md). Seattle's revisited 365-day heavy-rain proxy has Brier 0.073817 versus previous EWMA 0.080330; Germany's 1,096-day demand forecast gives MAE 40.421392 GWh/day versus weekly seasonal naive 49.234460, but the earlier frozen learner (34.62313) remains stronger. Matched conventional estimators tie exactly. On a declared ideal Bloch carrier, H-only recognition of future Z requires one added channel, H/S requires two. Eight focused controls and exact source-pinned replay; reused archive holdouts, no hardware or field validation.

**Additional developed global challenge — [ATHENA v11: space-mission safety and observation integrity](../../../ATHENA_SPACE_MISSION_SAFETY.md).** Civilian spacecraft research, including the ISRO-oriented track: implemented recognition-based observation-integrity and retained-history simulation, extended through v11. Its recorded 16 December Python 3.12 CI run passed **101 ATHENA tests**; the engineering archive includes 12 certificate-labelled results and a separate v11 study. The source and detailed results remain access-controlled; synthetic software evidence is not flight validation or ISRO endorsement. This is a separate developed application alongside the 15-domain / 30-check public programme.

## Held-out results

Candidate = development-selected residual correction, with the zero-correction (persistence) option; conventional comparator = development-selected best of six ordinary forecasts. The whole holdout is scored without reselection. Lower is better; units differ. The adjacent proxy tasks are deliberately labelled.

| Archive / series | Paired / planned | Persistence | Candidate | Selected conventional | Scope |
|---|---:|---:|---:|---:|---|
| UCI Beijing hourly PM2.5, 24-hour-ahead | 8,566 / 8,760 | 67.26500 | 67.26500 | 68.29479 | MAE, µg/m³; correction selected zero |
| Acea Petrignano well P24, next day | 899 / 912 | 0.10274 | 0.10274 | 0.10274 | MAE, source depth unit; tie |
| Acea Petrignano well P25, next day | 899 / 912 | 0.05218 | 0.05128 | 0.05218 | MAE, source depth unit; **1.72%** lower vs persistence |
| Cboe VIX close, next observed trading session | 1,787 / 1,787 | 1.20095 | 1.20095 | 1.20095 | MAE, index points; market-volatility proxy, tie |
| Seattle heavy rainfall, next day | 365 / 365 | 0.10959 | 0.10959 | 0.08033 | Brier; **conventional EWMA wins**, not storm-warning accuracy |
| USDA wheat, Australia, next annual total | 15 / 15 | 6,418.53 | 6,418.53 | 6,544.93 | MAE, thousand tonnes; correction selected zero |
| USDA wheat, India, next annual total | 15 / 15 | 4,345.53 | 3,801.52 | 6,381.60 | MAE, thousand tonnes; **12.52%** lower vs persistence, 40.43% lower vs selected moving average |
| USDA wheat, United States, next annual total | 15 / 15 | 4,282.67 | 4,282.67 | 4,325.01 | MAE, thousand tonnes; correction selected zero |

Total coverage is 12,561 / 12,781 planned *series-targets*, not independent people, sites, or validation trials. There are 220 explicitly omitted targets. Do not aggregate the incomparable losses. Only P25 and India select a nonzero correction. The India holdout is small (15 years); publication-vintage revisions may matter. Candidate and persistence ties are **not new algorithmic benefits**. No uncertainty interval or population-generalization claim is made. This is a retrospective exploratory protocol, not a preregistered independent trial. More capable, feature-matched specialist models and prospective tests remain necessary.

Source: [manifest](manifest.json) records exact immutable source mirror commits, SHA-256 digest, scope/unit, calendar and chronological boundaries. [Python certificate](certificate.json) records all per-model integer losses, denominators, counts, model choices, record hashes and source/runner hashes.

## Mathematical carrier and exact zero specialization

For a series, retain (target label, origin label, measured reading or missing, candidate forecasts, correction states). A target t with horizon h has origin i=t-h. All computations are integers at scale S=1000 (archive decimals are rounded ties-to-even). At each obtained observation y_i, only if y_(i-h) is also available, update each residual state

    z_i(a) = round_even(((100-a) z_(i-1)(a) + a (y_i-y_(i-h)))/100)

with a in {0,5,20,50} and z initially zero. Missing observations preserve the state, never substitute zero. The forecast is the bounded reading y_i+z_i(a); at a=0 the state remains exactly zero by induction and the forecast specializes to bounded persistence. The forecast at target t is invariant under changing any reading after its origin. The demonstrated operation is conventional residual exponential smoothing with a retained, typed evidence record and exact replay; no novel accuracy theorem is asserted.

The conventional family uses the same reading history: persistence, trailing mean of 3 or 7 available positions, one-horizon drift, and direct level EWMA at 20% or 50%. Select the first minimum development loss in the declared order. Candidate ties select zero first. A 10 mm precipitation threshold creates a measured binary *proxy*; clip all event estimates to [0,1], and score exact Brier loss. Numeric estimates use MAE. All model families share the same paired targets; a missing reading or missing forecast origin is counted explicitly. The denominator is paired_count*S for MAE and paired_count*S² for Brier. Calendar gaps are explicit; VIX uses observed session rows, not calendar-day timing. Wheat years marked provisional or projected are excluded. All historic labels assume readings available at the represented index; original publication timestamps were not verified.

## Replay without installing libraries

Python 3.12 only. Acquire the five original files from the pinned [manifest](manifest.json) into a separately controlled data directory, using each exact `filename`. The mirror links open the exact blob; download its raw bytes. Where redistribution or use is restricted, obtain permission or use an authorized equivalent under a new manifest; raw data are not redistributed here. Original source sites are linked in the manifest.

From repository root:

```sh
cd applications/external_benchmarks/global_challenge_pilots
python3.12 -B -m unittest -v test_benchmark
python3.12 -B benchmark.py verify --data /absolute/path/to/pilot-data
python3.12 -B benchmark.py bench --data /absolute/path/to/pilot-data --certificate /tmp/pilot-replay.json
python3.12 -B benchmark.py shadow --data /absolute/path/to/pilot-data --dataset wheat --series IN
python3.12 -B benchmark.py export --data /absolute/path/to/pilot-data --dataset pm25 --series pm2.5 --output /tmp/pm25-holdout.csv
```

The verify command recomputes the certificate using the exact archived inputs and checks equality (not just a self-reported digest). Bench and export refuse to overwrite an existing file; wrong bytes, chronology or replay mismatch fail closed. Export includes **every planned holdout target** with source/receipt hash, archived origin, paired/missing status and both model predictions. Shadow emits an uncommitted archive-only estimate. Neither emits authenticated field observations, pretends an old archive was a live forecast, or writes the operations database.

Local verification: Python 3.12.16; eight focused unit controls pass (catalog alignment, missing data, causal suffix, holdout selection, exact rounding/Brier, archive tamper and certificate tamper). All five source hashes and all eight series re-execute; PM2.5 CSV coverage and loss sums independently reconcile (8,566 paired, 99 missing outcomes, 95 missing origins).

## 30-contract implementation-to-field matrix

[The matrix](application_matrix.tsv) covers the exact existing service contract IDs, including non-forecast audits. It specifies the required independent record, candidate data source or authorized partner, a conventional comparator and acceptance measure. The named source candidates for untested contracts are acquisition plans, not already acquired data. Direct/related evidence currently exists for five contracts via these pilots (including adjacent proxies); grid load and AI external benchmark links are adjacent only, not outage or source-link field validation. All others await domain-specific datasets. Never substitute a simulated or unrelated dataset for a required independent outcome.

Existing related results: [external benchmarks](../README.md), [application verification](../../recognition_ops/APPLICATION_VERIFICATION.md), [prospective learning](../../recognition_ops/PROSPECTIVE_LEARNING.md), [grid cohort pilot](../../recognition_ops/POWER_GRID_PILOT.md). In particular the prior grid-load benchmark is not outage prediction; raw-language AI evidence includes limited coverage and negative results.

## Deployment boundary

The existing operational service supports application templates, reviewed CSV previews, source-bound receipts, retained records, reports and an authenticated single-host deployment. This new runner is a self-contained offline component suitable for controlled evaluation, **not an automatically deployable clinical, financial, grid, emergency or other safety-critical decision system**.

For every contract:

1. Obtain legal access, data-use permission, independent labels, domain-owner approval and the correct units, source identity, required record fields and chronology. Adopt the full planned population and freeze the matched comparator, threshold, selection protocol and acceptance tolerance *before* outcomes arrive.
2. Use [site deployment and acceptance](../../recognition_ops/SITE_ACCEPTANCE.md) and the [operator workflows](../../recognition_ops/APPLICATION_WORKFLOWS.md) for a staging service with authenticated reviewers and least-privilege ingestion. For a new source, map archive units/calendar to the specific contract, validate missing and duplicate records, and review its CSV template. Do not load the archive-only export as a prospective or field receipt.
3. For forecasts and audits, use the existing [matched field benchmark](../../recognition_ops/field_benchmark.py) with actual issue/observation times, distinct sources and a registered cohort. Use site-held-out and prospective validation, appropriate conventional specialist comparators, and document false clears, missed observations, uncertainty, adverse regimes, drift and rollback. Require independent domain-owner sign-off and operations/security acceptance for any real decision.
4. Until those gates close, deploy only as an isolated staging or shadow evaluation, with human review and no automatic action. No live production service, private data, external account, or infrastructure was changed by this increment.

A replay certificate proves the declared finite computation on pinned bytes; it does not prove the observations truthful, a causal mechanism, model superiority, or certification by an external authority.
