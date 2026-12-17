# Prospective learning verification — 17 December 2026

Scope: Recognition Operations **0.6.0**, database schema **3**, seven supported
prospective-learning contracts. This development extends the learning workbench
at commit `d57bc957e7e2147b0530de669cccd09df885e4f1` and the reviewed wording fix
`8dc6821824e80206e04574fa5842563b0ca10357`.

All new execution evidence below uses disposable synthetic databases and an
explicit test clock. No customer dataset, infrastructure feed or actual field
deployment was used.

## Executed gates

Runtime: Python **3.12.16**, Node **24.24.0**.

| Check | Observed result |
| --- | --- |
| Preserved original application replay | PASS: 15 challenges, 30 examples, 30 reversals, 30 missing inputs rejected, 90 transitions |
| Full application Python discovery | **280 tests collected: 279 passed, 1 optional calculator execution skipped**, 14.571 seconds; no failures |
| Frontend data/helper tests | **42 passed**, including 10 prospective tests; no skips or failures |
| Focused prospective/store integration | **69 passed**: 21 new core/migration, 8 CLI, 6 HTTP and 34 existing storage tests |
| Actual FastAPI to JavaScript presenter | All seven contracts passed preview, guarded registration, outcome completion, next estimate and report |
| JavaScript syntax and HTML wiring | Passed; 274 unique IDs, 219 literal JavaScript DOM references resolved, no nested forms |
| Synthetic demo through the real command dispatcher | Completed: 44 registrations, 42 completed outcomes, 1 pending, 1 overdue; verified 89-event ledger |
| Public-release text scan of materialized application workspace | Passed using the unchanged repository audit implementation |
| Local Docker execution | Not run: Docker is unavailable in this executor; the Actions workflow runs the actual container gate |
| Real browser rendering/interaction | Not run: a supported local Chromium executable was unavailable |

The optional calculator execution was not configured for this full discovery
run. Its source and adapter are unchanged; the earlier actual-backend run is
documented separately in [learning verification](LEARNING_VERIFICATION.md).
The new prospective learner is a classical evidence adapter and does not claim
new quantum performance.

The preserved baseline remained in portable equation replay mode with digest:

```text
76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5
```

The concrete food-supply control retained an 18-minute excursion against a
12-minute synthetic allowance, exposing six excess minutes. Independent loggers,
custody records and quality assays remain necessary for real shipments.

## What the new loop demonstrates

For each of the seven application contracts, tests registered a prediction
before a future target, completed its outcome later, and reviewed the next
estimate using that newly retained outcome. The first numerical control had
source forecast 100 and later observation 110; the next adaptive estimate was
**102** at rate 0.2. A warning initially assigned probability 1 received a
complete no-event outcome; its next same-channel probability was **0.8**.
Earlier registered values did not change.

The separately executed demo fixes rate 0.2 and minimum history 5. Each control
has fourteen completed outcomes, with nine scored and five warm-up records:

| Control | Original MAE (cm) | Adaptive MAE (cm, rounded) | Result |
| --- | ---: | ---: | --- |
| Persistent +10 cm bias | 10 | 1.576108527161 | Improved |
| Source already correct | 0 | 0 | Equal |
| Bias disappears after five outcomes | 0 | 3.233792983950 | Worse |

Two additional forecasts remain unresolved. The report separates **1 pending**
from **1 overdue**, without inventing an observation for either. Its totals are
44 registered, 42 completed, 27 scored and 15 warm-up. Report generation leaves
the verified 89-event checkpoint unchanged. Fresh record IDs make the demo's
ledger head different across runs; the values, scores and counts are repeatable.

This is an injected-clock software control. It does not establish prospective
performance observed by an independent party, field accuracy or a universal
improvement claim. Adverse results remain present.

## Integrity and recovery checks

The new tests cover future target requirements, binary minimum lead and complete
windows, source associations, nonnegative domains, bounded exact decimals and
stale outcomes. Training uses the later of submitted availability and server
receipt, strictly before the next issue time. A delayed label cannot backdate
learning. Equal receipt times form a shared update batch; host-clock regression
pauses prospective operations.

Checkpoint, model state and normalized proposal digests bind registration to
the reviewed input. Changing the baseline, target, configuration or intervening
ledger rejects a new request. Exact retries recover the existing event even
after the target/checkpoint has become stale. Separate request IDs cannot
replace an outcome or register the same target again. Ordinary imports cannot
claim a target reserved by the prospective workflow.

Schema-3 verification reconstructs every prospective prediction and outcome
from its earlier ledger prefix. It checks state, source history and exact losses
in addition to hashes, foreign keys and relational projections. Synthetic/field
modes, source channels and configuration histories remain separate. Ordinary
historical uploads do not seed the new learner.

CLI tests force a receipt-save failure after database commit, observe exit code
3, and recover the same retained operation into a new private receipt file.
Read-only roles cannot register/complete; unauthenticated requests are rejected.
Frontend tests keep the exact request body/key across uncertain retries and
reject stale cross-application/session responses.

## Migration and backup correction

Both schema **1→3** and **2→3** paths were tested against disposable old-schema
databases. They require the expected source version, create an exclusive private
backup, verify it, add the new storage, and preserve the historical count/head.
Injected migration failure restores the older schema and retains its verified
backup. Existing backup destinations and failed integrity/checkpoint checks stop
before schema changes.

Independent review reproduced a backup-path collision in a disposable schema-2
database: selecting SQLite's own journal path could interfere with migration.
The implementation now rejects the source, its `-journal`, `-wal`, `-shm` paths,
resolved aliases and same-file targets before touching storage. Preservation
tests cover both migration and ordinary backup. No live workspace was upgraded
as part of these checks.

## Deployment and remaining evidence

The application workflow builds the container and exercises authentication,
original CSV/CLI operations, a future prospective registration, exact request
replay and persistence of the locked pending prediction after a container
restart. Its GitHub Actions result is separate from the local checks above.

The release remains a bounded single-host pilot with at most 1,000 prospective
registrations per workspace. All registered predictions remain in coverage
counts; loss averages use completed, scoring-eligible outcomes. The report
cannot identify unregistered opportunities. Overlapping windows may be
correlated, so record counts do not establish independent sample sizes.

Independent source truth, population coverage, host-clock honesty, external
checkpoint retention, field performance and site acceptance remain separate
obligations. No synthetic observation is labeled as a validated field result.
