# Recognition Operations verification record

Date: **16 December 2026**. Runtime: **CPython 3.12.16**. Contract version:
`recognition-ops-1`; service version: `0.1.0`.

## Local supported execution

| Check | Observed result |
| --- | --- |
| Frozen application-first replay | PASS: 15 challenges, 30 examples, 30 reversals, 30 rejected missing inputs, 90 transitions, portable equation mode. |
| Contract regressions | 32 test methods passed; the catalog test exercises all 30 contracts and their explicit policies. |
| SQLite persistence regressions | 24 test methods passed, including transaction rollback, concurrent identical requests, corruption detection, backup/restart and external checkpoint controls. |
| HTTP/configuration regressions | 16 test methods passed, including all 30 contracts ingested atomically through the API, authentication, exact arithmetic, CSV, retries, body limits and a stalled-body timeout. |
| Browser script | `node --check applications/recognition_ops/static/app.js` passed. Static DOM reference check resolved all 106 unique IDs and declared label targets. |
| Browser data-helper regressions | 6 Node 24.24.0 tests passed: exact large-integer display, unsupported-browser handling, unchanged export bytes and preserved forecast/schedule fields during completion. |
| Native service over TCP | The documented CLI started with generated credential files; authenticated catalog returned 30 contracts; exact decimal input and idempotent retry passed; shutdown followed by offline count/head verification passed. |
| Existing public-release regressions | 19 test methods passed; full repository text/privacy/claim audit returned `PASS_PUBLIC_RELEASE_AUDIT`. |
| Existing navigation gate | 8 test methods passed. |

The application suite totals **72 test methods**. Test data are synthetic and
explicitly configured. These checks establish the observed software behavior, not
domain forecast accuracy or independent source truth. The dependency-pinned HTTP
test client emits an upstream deprecation notice for its supported `httpx` adapter;
the tests complete successfully.

The baseline digest remains:

```text
76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5
```

## Hosted release verification

The main-branch [Recognition Operations run 49739887755](https://github.com/Parveen117/Recognition-Kernel-Framework/actions/runs/49739887755)
completed successfully at the immutable v3.3 source commit
`2c0684f23ecd5abe467163e50519ab06fa28b925`. It passed all 72 Python 3.12 tests,
6 Node 24.24.0 tests, the frozen application replay, image build and a real-container
check of unprivileged execution, authentication, exact decimal ingestion and
persistence after restart. The smoke check rediscovers the host port after Docker
restart because an automatically allocated host port can change.

The same commit's [repository checks run 49739887885](https://github.com/Parveen117/Recognition-Kernel-Framework/actions/runs/49739887885)
passed the existing audit and navigation gates. The
[v3.3 archive receipt](../../provenance/2026-12-16/zenodo_archive_v3_3.json) records
byte agreement between the Zenodo archive and all 8,167 files at that commit.
This hosted verification paragraph and the receipt were added after archival;
they are not part of the immutable v3.3 source archive.

## Deployment gates

Docker is unavailable in the local execution environment, so the container build
and restart test were **not run locally**. The dedicated
[Recognition Operations workflow](../../.github/workflows/recognition-operations.yml)
builds the image and runs the real-container authentication, non-root identity,
ingestion and restart-persistence check on a supported hosted runner. Review the
successful workflow for the release commit before deploying that image.

The cloud browser could not connect to the isolated local preview. Visual browser
inspection and an actual operator pilot therefore remain open checks. Functional
API, static-script and native TCP checks are recorded separately above; they are not
reported as a visual browser pass.

For site acceptance, use the target host, configured thresholds and authorized real
data; exercise its HTTPS/access configuration, backup recovery and expected record
volume. For power-grid performance, register the intended population of windows,
including quiet and pending windows, and compare against independent outage records.
No real customer, patient or infrastructure dataset was used in this verification.

## Preserved boundaries

The original demo code and its commitment remain unchanged. The scoped environmental
audit repair is unchanged. Existing privacy patterns, claim checks, application-first
instructions, mathematical/source pins, author credits, rights notices and historical
release receipts remain in force. This change adds an operational adapter; it does
not rerun or promote unrelated theorem, grammar or hardware campaigns.
