# Learning workbench verification — 17 December 2026

Scope: Recognition Operations **0.5.0**, an additive learning workbench and optional
quantum calculator comparator. Development started from the application files at
Recognition-Kernel-Framework commit `e20d6273538c4c6713b2fc6bd091ff0a35b26634`.
The calculator executable closure is pinned to quantum-classical-provisional
commit `160a14b5647829d2b055bfc9e5ef6c56bd6a0d2f`.

## Executed checks

Environment: Python **3.12.16**, Node **24.24.0**, NumPy **2.3.5** for the optional
calculator experiment. No field data were supplied for these verification runs.

| Check | Observed result |
| --- | --- |
| Preserved `python3.12 -IB global_applications.py` | 15 challenges, 30 examples, 30 reversals, 30 missing inputs rejected, 90 retained transitions; PASS |
| Full application Python suite with the optional calculator checkout supplied | **245 tests passed**, 26.581 seconds, no skipped calculator integration |
| Browser data/helper suite under Node 24.24.0 | **32 tests passed**, including 10 learning-specific tests |
| JavaScript syntax and HTML ID wiring | Passed; no missing literal DOM references or duplicate IDs found |
| Learning demo through the real command dispatcher | Private output written; 42 synthetic observations, verified 46-event temporary ledger, unchanged checkpoint |
| Actual FastAPI report/preview through the JavaScript presenter | Passed; 8 synthetic crop records, 3 scored forecasts, estimate 108.3222784, matching ledger/configuration/model state |
| Quantum example and run through the real command dispatcher | `status=completed`; actual pinned `fit`, warm-start `load_packet`, and `assess` calls executed |
| Local Docker build/restart smoke | **Not run:** Docker executable unavailable |
| Real Chromium interaction/rendering smoke | **Not run:** Playwright headless executable and Chromium binary unavailable; attempted processes cleaned up |

The preserved replay remained in **portable equation replay** mode with digest:

```text
76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5
```

The first concrete application check retained an 18-minute cold-chain excursion
against a synthetic 12-minute allowance, exposing six excess minutes. Independent
logger calibration, custody and quality assays remain necessary for real shipments.

### Reproduction

```sh
python3.12 -c 'import sys; assert sys.version_info[:2] == (3, 12)'
python3.12 -IB global_applications.py
RKF_TEST_QUANTUM_BACKEND=/path/to/pinned/calculator \
  python3.12 -B -m unittest discover -s applications/recognition_ops -t . -p 'test_*.py' -v
node --test applications/recognition_ops/test_frontend.cjs applications/recognition_ops/test_pilot_frontend.cjs applications/recognition_ops/test_application_frontend.cjs applications/recognition_ops/test_learning_frontend.cjs
```

Without the optional backend environment variable, the actual calculator test is
explicitly skipped; the ordinary suite does not pretend to execute it. The
application CI also contains container build and restart-persistence checks;
their GitHub Actions result is separate from the local results above.

## Numerical learning controls

The predeclared synthetic demonstration uses rate 0.2 and five available prior
labels before scoring. Fourteen observations per control yield nine scored rows.

| Control | Original MAE (cm) | Adaptive MAE (cm, rounded) | Interpretation |
| --- | ---: | ---: | --- |
| Persistent +10 cm bias | 10 | 1.576108527161 | Correction helps this fixed control |
| Source already correct | 0 | 0 | No advantage over the source |
| Bias disappears after warm-up | 0 | 3.233792983950 | Retained correction harms this control |

The controls were not used to select a winning rate. The full report exposes
warm-up counts, per-prediction prior-label counts, exact loss sums and denominator,
pending/excluded records, model state and snapshot fingerprints.

## Actual bounded quantum comparison

The synthetic example has four binary feature patterns per chronological split:
initial training, later training and holdout. Feature patterns repeat across
splits, with separately declared episode identities. This is a wiring and
calibration control, **not unseen-pattern generalization**. Both features use
declared bounds and half-turn encoding `linear-phase-0-32-half-even-v1`.

Settings were fixed before assessment: one restart seed **41**, one sweep,
the fused compiler, and separate evaluator caches. Both later models train on
the same later batch. Holdout examples are constructed only after the models
are frozen; their hashes remain unchanged after scoring.

| Model | Holdout correct | Holdout Brier loss | Training circuit executions | Objective evaluations | Exact executor work units |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen initial circuit | 2/4 | 1/4 | 144 | 36 | 79,052 |
| Cold later-batch circuit | 2/4 | 1/4 | 144 | 36 | 79,052 |
| Warm later-batch circuit | 2/4 | 1/4 | 144 | 36 | 64,808 |
| Classical conditional frequencies, later batch | 4/4 | 1/9 | Not applicable | Not applicable | Not compared |
| Classical conditional frequencies, initial + later | 4/4 | 1/16 | Not applicable | Not applicable | Not compared |

The warm circuit used fewer exact executor work units in this control but had
the same objective/circuit counts and no holdout accuracy or loss advantage.
Its initial training is an additional cost. A small bounded optimizer plateau
does not establish universal model failure, quantum advantage or learning speedup.
The results were retained without tuning settings against the holdout.

Execution was exact quantum-circuit **simulation on a conventional computer**,
with zero hardware jobs. Four simulated qubits, two encoded inputs and five
trainable angles are the reused model's declared scope.

## Integrity, chronology and failure controls

Tests include delayed and equal-time outcome availability; perturbing future
labels without changing earlier predictions; overlapping windows; grouping
isolation; pending/completed lineage handling; ambiguous duplicate targets;
and adverse drift. Model and ledger digests both bind a new-input preview.
Changing only the learning rate at the same ledger head is rejected when it
does not reproduce the reviewed model state.

HTTP and CLI checks cover authenticated read access, private non-overwriting
exports, unchanged evidence/policies, missing or unrelated databases, corrupt
history and safe diagnostics. Frontend checks cover exact decimal handling,
explicit display rounding, unchanged JSON exports, stale responses and clearing
loaded state on lock or application/settings changes.

The quantum adapter checks the full fourteen-file executable closure before
import, executes verified bytes in an isolated worker, and rejects unpinned
modules. Tests cover invalid provenance, future inputs, cross-split episode
leakage, duplicate IDs, exact encoding endpoints/rounding, missing or altered
backends, frozen-model/input immutability and real warm-start parameter reuse.
Resource exhaustion, timeout or worker failure yields `unavailable` with a
nonzero CLI result, rather than a partial or substituted success.

## Remaining evidence

Independent domain observations, population coverage, prospective learning runs,
held-out field performance, useful operational decisions and deployment acceptance
remain separate. The browser-rendering and local-container gaps above are stated
explicitly. Existing deployment, privacy, claim and source boundaries continue
to apply; no historical proof packet or original application replay was changed.
