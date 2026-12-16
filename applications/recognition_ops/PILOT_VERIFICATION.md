# Power-grid pilot verification — 16 December 2026

This stage adds an operational cohort workflow to Recognition Operations 0.2.0
(database schema 2). It starts from main commit
`45d3f62658f7d0ecaa7635dbf7746c0e1a007e14`. The previous service release and its
[verification record](VERIFICATION.md) remain part of the repository history.

## Supported execution

Local execution used **CPython 3.12.16** and **Node 24.24.0**, with the existing
pinned application/test requirements. The application-first frozen replay ran
before application development: 15 challenges, 30 examples, 30 reversals,
30 missing-input rejections and 90 transitions passed. Its digest remains
`76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5`.

| Gate | Observed local result |
| --- | --- |
| Application contracts, persistence, HTTP, pilots and site checker | 119 Python tests passed. |
| Browser data helpers | 16 Node tests passed, including the six prior regressions. |
| Public-release audit regressions | 19 tests passed. |
| Mathematics navigation | 8 tests passed. |
| Native HTTP service | Started as a real TCP process; pilot registration, CSV ingestion, completion, report and restart persistence passed. |
| Site-check CLI against that service | All seven read-only checks passed, including full-cohort counts. Output omitted the generated bearer credential. |
| Static assets | HTML, application scripts and stylesheet served successfully. |
| Browser visual inspection | Not performed. Asset delivery and helper tests do not establish visual acceptance. |

Reproduce the bounded automated checks:

```sh
python3.12 -IB global_applications.py
python3.12 -m unittest discover -s applications/recognition_ops -t . -p 'test_*.py' -v
node --check applications/recognition_ops/static/app.js
node --check applications/recognition_ops/static/pilot-data.js
node --test applications/recognition_ops/test_frontend.cjs applications/recognition_ops/test_pilot_frontend.cjs
python3.12 -m unittest scripts.test_public_release_audit proof_lab.test_mathematics_index -v
python3.12 scripts/public_release_audit.py
```

The Recognition Operations workflow also builds the container and runs
`python -m applications.recognition_ops.container_smoke`. That check exercises
the unprivileged process, authentication, 30 contracts, exact decimals, pilot CSV
completion, restart persistence and the real HTTP site checker. Hosted results
belong to their exact Actions commit; see the release's CI and archival receipt.

## What the new regressions establish

- Every planned subject/window remains in the report. Missing records, pending
  evidence, future windows and mismatches contribute no observed quiet outcome.
  Coverage uses all due cells, while precision and recall use explicit evaluated
  denominators. Zero denominators remain undefined.
- Plan identity, policy, subjects, windows, event definition and source bindings
  are immutable. Retrospective enrollment is distinguishable from enrollment
  before the monitoring period.
- A completion preserves its original prediction, warning/window timestamps and
  source references. Later source additions cannot qualify an earlier warning
  that lacked its forecast source. Competing or broken completion chains remain
  conflicts; they cannot increase evaluated counts.
- The report and its audit checkpoint come from one database snapshot, including
  when another connection ingests concurrently. Saved results are interpreted
  under their supported historical format without reapplying today's freshness
  clock to old evaluated observations.
- The explicit schema-1 upgrade verifies an exclusive backup and preserves all
  old audit rows and their count/head. An injected failure after additive schema
  changes rolls the source back byte-for-byte while retaining the verified backup.
  Unsupported, tampered or checkpoint-mismatched sources cannot migrate.
- HTTP tests exercise role boundaries, strict CSV/JSON input, atomic rollback,
  retry identity, equivalent timezone windows, source/profile exclusions and
  private report export. UI helper tests preserve original upload/download bytes
  and reject inconsistent report totals before displaying a performance ratio.
- Site-check tests exercise total request deadlines, rejected redirects, verified
  TLS, strict bounded JSON, private credential files and exclusive sanitized
  report output. The checker uses fixed read-only routes and cannot approve a site.

## Concrete native-service control

A synthetic plan contained two assets and two completed time windows: four due
cells. One warning was retained pending, then completed through a linked record.
The report returned **one evaluated hit and three missing cells**, with exact
coverage **1/4**. Restart preserved the plan, all counts and the audit checkpoint.
Precision and recall were both 1/1 in that single evaluated example; those values
are a control result and provide no field-performance estimate.

## Hosted execution and archive addendum

At release commit `486bd638b580a5598576611fef66b2c890680bab`, both main workflows
completed successfully:
[Repository checks](https://github.com/Parveen117/Recognition-Kernel-Framework/actions/runs/49765321488)
and [Recognition Operations](https://github.com/Parveen117/Recognition-Kernel-Framework/actions/runs/49765321494).
The hosted application job passed all 119 Python tests, all 16 Node tests, the
container build and the unprivileged container's authentication, complete-cohort
CSV import, restart-persistence and site-preflight checks. The repository job
passed all 19 audit and 8 navigation tests and the full public-release text audit;
unaffected scientific campaigns were not selected.

Zenodo version [10.5281/zenodo.25281563](https://zenodo.org/records/25281563)
archives that exact source. All 8,179 files matched its Git blobs byte-for-byte;
see the [archive receipt](../../provenance/2026-12-16/zenodo_archive_v3_4.json).
This addendum was recorded after archival and is outside the immutable v3.4 ZIP.

## Remaining site and evidence requirements

The selected public hostname, authorized warning stream and independently
observed complete-window dataset have not been supplied. No public application
instance or real-data performance study is claimed by this record. The release
provides the deployment package, [pilot procedure](POWER_GRID_PILOT.md) and
[site checker/acceptance procedure](SITE_ACCEPTANCE.md) for that next step.

Authentication remains three role credentials for a single-host pilot. This is
not individual identity management or a multi-tenant service. Integrity checks
remain proportional to retained history; larger campaigns require measured
capacity planning. Independent source truth, external checkpoint custody,
domain acceptance, operational backup recovery and a browser/accessibility
review remain separate evidence requirements.
