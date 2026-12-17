# Optional calculator learning comparison

This adapter runs the existing Native Relational Quantum Calculator's small
trainable circuit on explicitly supplied application records. It compares a
model trained from scratch with a model resumed from an earlier training batch,
then evaluates both on a later holdout. It also reports simple classical
comparators using the same encoded features.

The adapter supports three binary warning applications:

- `grid.warning_outcome`
- `climate.storm_outcome`
- `disaster.flood_warning_outcome`

It is an offline experiment. It writes no service records, changes no deployed
policy, and performs no grid operation, forecast publication or hardware job.
Numeric forecasts and deterministic arithmetic/integrity checks keep their
existing contracts. The calculator model is a four-qubit classical simulation;
its training optimizer also runs on the CPU.

## Source and integration

The calculator remains in its own checkout. The adapter uses
[`self_learning.py` at `160a14b`](https://github.com/Parveen117/quantum-classical-provisional/blob/160a14b5647829d2b055bfc9e5ef6c56bd6a0d2f/native_relational_qc/self_learning.py)
and its fourteen pinned Python dependencies. It actually calls `Example`,
`Evaluator`, `fit`, `load_packet` and `assess`. No replacement simulator or
copied calculator implementation is included here.

All executable calculator source bytes are checked before import. An isolated
Python subprocess imports only the verified byte snapshots, ignoring checkout
`pyc` files and preventing additional unpinned calculator modules from loading.
The report records the source SHA-256 values and exact repository revision.
The operating system, Python and NumPy installation remain trusted runtime
dependencies; this is not a sandbox for arbitrary untrusted Python packages.

Use Python 3.12 and NumPy `>=1.26,<3` in the interpreter running this command.
Qiskit and a hardware account are not required. The calculator's own source
notices remain effective; this adapter does not add a redistribution licence.

## Try the small synthetic example

Create a private output directory outside a public repository, then run:

```sh
python3.12 -m applications.recognition_ops quantum-learning-example \
  --output /absolute/private/example.json

python3.12 -m applications.recognition_ops quantum-learning-run \
  --backend /absolute/path/to/quantum-classical-provisional \
  --dataset /absolute/private/example.json \
  --output /absolute/private/comparison.json --steps 1
```

The output file is created with mode `0600`; an existing file is never
overwritten. A missing, changed or unsupported calculator produces an explicit
`status: unavailable` report and exit code 2. Resource or wall-time exhaustion
does the same. There is no substitute classical calculation reported as a
completed quantum-circuit fit.

The example has four labelled rows in each of three chronological splits.
It repeats the four XOR feature patterns with distinct event and episode IDs.
These are later instances of known synthetic patterns, not unseen-pattern
generalization or observations of a power grid. Source manifests are labelled
synthetic. Actual field performance remains open.

## Input contract

`quantum-learning-example` writes a complete input example. The required
top-level fields are:

| Field | Meaning |
| --- | --- |
| `schema` | `recognition-quantum-learning-dataset-v1` |
| `application_id` | One of the three binary-warning applications above |
| `evidence_kind` | `synthetic` or `observational` |
| `evaluation_at` | Explicit-offset timestamp by which every supplied outcome is available |
| `sources` | 1–64 objects with unique `id`, source `sha256` and `description` |
| `features` | Exactly two declared feature contracts |
| `splits` | `initial_train`, `later_train`, `holdout`, each with 4–16 rows |

Each feature has `name`, `unit`, `lower`, `upper`, `encoding` and `provenance`.
The bounds and original measurement/preprocessing meaning must be declared
before looking at the holdout. Values and bounds use plain decimal strings;
exponents, nonfinite values, numeric JSON values and out-of-bounds inputs are
rejected. Nothing is silently clipped or scaled using test data.

The encoding is `linear-phase-0-32-half-even-v1`:

```text
phase_step = round_half_even(32 * (value - lower) / (upper - lower))
angle = phase_step * pi/32
```

It maps declared endpoints to a half turn, 0 and pi, rather than almost a full
rotation. A binary feature with bounds 0 and 1 therefore maps exactly to phase
steps 0 and 32. Half-even tie rounding is explicit. Interior values can merge
after quantization; the maximum reconstruction rounding error is one sixty-fourth
of the declared range. The classical comparators receive the same encoded
pairs, including any resulting collisions.

The calculator's allowed historical feature labels are restricted. The wrapper
uses `point_only` as a **legacy API compatibility tag**, while the outer feature
contract records the actual application encoding. It does not claim that these
user records are the historical EMK point-response task or a native derivation
of their physical dynamics.

Each row requires:

| Field | Meaning |
| --- | --- |
| `id` | Globally unique event ID across this dataset |
| `group_id` | Correlated episode ID, which may not cross splits |
| `values` | Exactly two decimal strings in the declared order |
| `feature_available_at` | Time both inputs were available |
| `predicted_at` | Forecast/decision issue time |
| `window_end_at` | End of the complete target observation window |
| `outcome_available_at` | Time the completed outcome became available |
| `outcome` | Integer 0 or 1; both classes must occur in each small split |
| `feature_source_ids` | Two registered source IDs, one for each input |
| `outcome_source_id` | Registered outcome evidence source ID |

Every row must satisfy:

```text
feature_available_at <= predicted_at < window_end_at
window_end_at <= outcome_available_at <= evaluation_at
```

All initial-batch outcomes must be available before the first later-batch
prediction. All later-batch outcomes must be available before the first holdout
prediction. A correlated episode may have several rows within a split but may
not be divided between splits. An asset can occur in different independently
declared episodes; `group_id` should identify the episode, not merely a device.

These checks validate the supplied provenance and its consistency. They cannot
authenticate source documents, detect fabricated timestamps, or establish that
an operator never inspected the holdout outside this run. Source references are
never fetched. Data retention and consent remain with the operator's existing
systems.

## What the comparison measures

The sequence is fixed before evaluation:

1. Train an initial model on `initial_train`.
2. Train a cold model on `later_train` from the fixed seeded initialization.
3. Train a warm model on the **same** `later_train`, beginning at the saved
   initial model parameters.
4. Freeze all three models, then assess the later holdout without parameter
   selection or retries using its score.
5. Report Laplace-smoothed empirical conditional-frequency baselines trained
   on the later batch alone and on the pooled initial/later batches.

Both later fits have one predeclared restart seed, 41; the same one or two
coordinate sweeps; and identical execution/work caps. The phase compiler is
`fused`. Every fit retains the optimizer's actual parameter/loss trace, dataset
hash, selected model, objective evaluation count, circuit executions, executor
work and measured wall time. Holdout execution costs are separate.

**The initial fit is an additional warm-start cost.** Comparing update costs
alone does not establish cheaper total training. Wall time from one run is not
a qualified speedup. The report retains worse, equal and better holdout losses;
it never promotes a training-loss decrease to guaranteed future improvement.

Exact holdout Brier loss, correct/example counts and per-record probabilities
are retained. Circuit probabilities describe this model's readout; they are
not independently calibrated real-world risk probabilities. A classical
baseline can outperform it, and that result is kept.

The maximum input is 128 KiB and 48 rows. Each fit has at most 2,000 circuit
executions and 6,000,000 exact executor work units. A worker has a 120-second
wall-time ceiling; exhaustion returns no completed comparison. NumPy/BLAS
thread counts are fixed to one for the worker. These limits support a small
offline experiment, not continuous production training on arbitrary datasets.

## Python interface

```python
from applications.recognition_ops.quantum_learning import run_experiment

report = run_experiment(calculator_checkout, dataset_dict, steps=1)
```

Invalid datasets raise `QuantumLearningError` with a fixed diagnostic. An
unavailable backend produces a report with `status: unavailable`. The original
input object is not modified. The result binds the original holdout, feature
contract, source manifest and all three encoded split hashes.

## Focused verification

```sh
python3.12 -m unittest applications.recognition_ops.test_quantum_learning -v

RKF_TEST_QUANTUM_BACKEND=/absolute/path/to/quantum-classical-provisional \
  python3.12 -m unittest applications.recognition_ops.test_quantum_learning -v
```

The first command checks temporal and episode leakage, duplicate identities,
source binding, exact encoding boundaries, malformed inputs, unverified-code
rejection, unavailable results and private non-overwriting output. It explicitly
skips the optional calculator execution when no checkout is supplied.
The second also executes the actual pinned trainer, checks that the warm start
uses the earlier saved parameters, verifies that neither fit receives holdout
IDs, and checks frozen-model and input hashes after evaluation.

The original 30-application replay and its certificate remain unchanged.
