# All-application workflow verification

Date: **16 December 2026**. Service version: **0.4.0**. Runtime: **CPython 3.12.16**
and **Node 24.24.0**. Evaluation contract: `recognition-ops-1`; database schema: `2`.

## Operator CLI extension: 0.4.0

| Check | Observed result |
| --- | --- |
| Complete application Python suite | **195 test methods passed** under Python 3.12.16, including the preceding 172 methods and 23 new CLI/transaction methods. |
| Local application commands | **15 test methods passed**. A catalog matrix exercises template, preview, guarded import, fresh-preview idempotent recovery and report for all 30 applications. |
| Guarded storage transaction | **8 test methods passed**. Two simultaneous connections using one checkpoint produce one commit and one conflict; stale state stops before evaluation; invalid later rows roll back. |
| Exact original input | Large integers and decimal totals remain exact. The input digest covers raw bytes, including BOM and CRLF controls; changed bytes reject import. |
| Private output and recovery | Existing output files and SQLite auxiliary destinations reject before import. Simulated post-commit write, deletion and replacement failures return recovery status; retry returns retained records without duplicates. |
| Time and report semantics | A current-clock evaluation can mark an observation stale after preview; reports retain the existing profile and half-open event-time filters. |
| Application-first replay | The original 30 examples, 30 reversals, 30 missing-input checks and 90 transitions passed with the unchanged digest below. |

Independent code review found that a receipt using SQLite's journal pathname could
be removed during commit while the old implementation reported successful delivery.
The fix rejects database/journal/WAL/shared-memory destinations before opening the
store and verifies the reserved output's file identity after writing. The original
reproduction now exits with validation status, opens no store, retains no new record
and leaves its checkpoint unchanged. Regression controls also cover directory aliases
and replacement files. This was corrected before integration.

The [local job guide](APPLICATION_CLI.md) documents the four commands and receipt
recovery. The container smoke path now invokes all four commands as UID 10001 against
the live service's SQLite volume, checks private file modes, exact results and
checkpoints, and verifies that the CLI-imported record survives service restart.
Docker remains unavailable locally; the hosted Recognition Operations workflow is
the execution gate for that packaged-container path.

## Earlier web workflow execution: 0.3.0

| Check | Observed result |
| --- | --- |
| Existing application-first replay | PASS: 15 challenges, 30 examples, 30 reversals, 30 rejected missing inputs and 90 retained transitions. |
| Complete application Python suite | **172 test methods passed**, including existing contract, storage, HTTP, power-grid cohort and site-acceptance regressions. |
| Added CSV tests | **17 test methods passed**, including parse/evaluate equivalence and missing-input behavior for all 30 applications, strict types, source lists, exact numeric transport and bounded safe diagnostics. |
| Added application-report tests | **26 test methods passed**, including all 30 result shapes, exact decimal totals and rational means, binary denominators, policy/unit separation, completed history, UTC boundaries, current-only reviews and malformed-history rejection. |
| Added HTTP workflow tests | **10 test methods passed**. All 30 applications completed authenticated schema/template download, isolated preview, atomic import, idempotent retry and report retrieval. |
| Browser data suites | **22 Node tests passed**, including six new application workflow tests and all existing exact-data and power-grid tests. |
| Frontend structure | 197 unique HTML IDs; all 156 static JavaScript ID references resolved. New controls have labels; forms are properly nested; explicit import is a separate button outside the preview form. |
| Native HTTP service | The documented CLI served the new static helper, schema and CSV template over TCP. Exact `0.1 + 0.2` preview/import, unchanged preview checkpoint, retry, report, offline shutdown verification and restart persistence passed. |
| Existing public-release rules | No findings on changed/new text files using the existing audit rules. The full repository audit and navigation gate run in hosted CI. |
| Patch hygiene | Python compilation for the extended container smoke check, JavaScript syntax and changed-file whitespace checks passed. |

The three added Python test modules contribute **53 of the 172** test methods.
Catalog matrices inside those methods exercise all thirty applications; the count
is not a claim of 172 independent field trials. Inputs are synthetic and policies
are explicitly declared for the tests.

## What the controls establish

Preview runs the real evaluator on an in-memory SQLite copy. A two-row issuer
sequence advances within the preview while persistent database bytes and the
audit checkpoint remain unchanged. A later invalid row returns a safe logical
CSV row number and leaves no partial import. A separate intervening transaction
between preview and import changes the duplicate-check decision at commit time.

The integration suite preserves `9007199254740993.3` through CSV, HTTP, exact
calculation, storage and restart. Blank nullable observations remain `null` and
produce pending evidence; other missing measurements remain insufficient. A
completed record retains its original pending ancestor, while the report counts
only the current outcome. Resolving an operator review does not rewrite that
outcome. Date filtering occurs after lineage resolution.

Reports reject malformed or forked histories, unsupported versions and invalid
metric types. The store refuses an oversized report instead of truncating it and
stops preview/report output if its ledger projections fail verification. Reports
state their uploaded-record scope, preserve profile/unit/version groups and leave
population coverage unknown.

## Reproduce

From the repository root, with the pinned operational dependencies installed:

```sh
python3.12 -IB global_applications.py
python3.12 -m unittest discover -s applications/recognition_ops -t . -p 'test_*.py' -v
node --check applications/recognition_ops/static/app.js
node --check applications/recognition_ops/static/application-data.js
node --test applications/recognition_ops/test_frontend.cjs applications/recognition_ops/test_pilot_frontend.cjs applications/recognition_ops/test_application_frontend.cjs
```

The frozen replay digest remains:

```text
76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5
```

The dependency-pinned HTTP test client emits an upstream Starlette deprecation
notice for its `httpx` adapter. The recorded suite completed successfully.

## Container and site checks

Docker is unavailable in the local execution environment, so no local container
pass is claimed. The extended
[Recognition Operations CI workflow](../../.github/workflows/recognition-operations.yml)
builds the image and executes the real container with an unprivileged user. Its
smoke check now also exercises the packaged application CSV schema/template,
static helper, isolated preview, atomic import, retry, report and restart
persistence, alongside the existing enrolled power-grid cohort and read-only
site preflight. Check the workflow result for the selected release commit.

No visual browser pass or external site deployment was performed. The HTML,
JavaScript data paths, real API payloads and native TCP service were checked
separately. Target-host HTTPS/access configuration, representative load, backup
recovery, authorized live sources and independent domain performance remain
site-specific work under the [site acceptance procedure](SITE_ACCEPTANCE.md).

This expansion changes application workflows and reporting. The original
`global_applications.py`, source pins, theorem evidence, environmental audit
exceptions and historical archive receipts are unchanged. No Zenodo release is
created by these workflow changes.
