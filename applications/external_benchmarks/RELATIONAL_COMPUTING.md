# Relational Computing — reference architecture and comparative validation

## Purpose

A computation need not expose its complete internal state if the retained
relations suffice for the declared target. But a correct-looking output
must not hide distinctions that would change the decision. This is a proposed
system architecture on top of existing classical, statistical and quantum
engines, not a new universal complexity class or replacement for arithmetic,
quantum mechanics, machine-learning algorithms, or established verifiers.

The finite [Recognition Completion](RECOGNITION_COMPLETION.md) adapter gives
the target-separation theorem and minimum static/adaptive query planner; the
[Relational Intelligence](RELATIONAL_INTELLIGENCE.md) adapter provides typed
language claims, scope, signed inference and proof replay. This stage adds an
executable task/evidence/decision/receipt contract and matched comparisons
with conventional computing. It is a **bounded end-to-end reference
implementation**, not an unrestricted or production-complete computer.

## 1. Architecture

```text
Task compiler: declared target + candidate carrier + observation catalogue
    -> backend / source adapter: classical, statistical, quantum-derived
    -> typed observations: authority, possible values, cost, ordered history
    -> compatible-candidate relation + model-specific recognition
    -> exact static / adaptive completion planner
    -> model-relative decision or explicit uncertainty, budget stop, conflict
    -> optional statistical calibration (population claim separate)
    -> hash-linked receipt + deterministic replay + source replay where available
```

In `relational_computing.py`, a task supplies the finite model, each named
probe, positive integer costs, a budget and a declared source allowlist. The
controller sees the task, not the hidden fixture identity. Observations can
report a set of possible readings; the controller intersects constraints
instead of pretending an uncertain value is exact. If the model becomes
inconsistent it retains the event chain and withholds a conclusion.
When a target differs across compatible worlds, the exact planner returns a
separating policy if one exists within budget. Its optimality is for **exact
future readings** and declared costs; uncertain measurements may require
more resources. A valid model-relative singleton is not external truth.

Each event has a sequence, previous hash, probe, declared source and outcome
set. Appending requires the expected head and charges the probe's cost.
The receipt binds the task and result; deterministic replay recomputes all
checks. An optional backend callback replays each source reading in the
simulated fixture. The allowlist is not source authentication; the head
lease is a protocol, not an implementation of persistent atomic transactions;
the declared finite candidate table may omit reality. The pipeline never
authorizes actual actuators. In particular, four-state signed evidence
conflict and an empty compatible model are not the same semantic condition.

This is an explicit finite operational adapter of the framework's
recognition/memory construction, not a construction of the full native lambda
carrier. Initial candidate identity, target, observations and ordered history
are retained. Projection to present readouts may lose target distinctions;
the completion contract tests exactly that loss.

## 2. Exact classical computation

All 32 five-bit inputs of majority (target is the majority value) were
executed. The controller received only requested bits; each receipt was
replayed against the declared fixture backend.

| Policy | Correct | Total bit requests |
| --- | ---:| ---:|
| Conventional full scan | 32/32 | 160 |
| Conventional optimized short-circuit | 32/32 | 132 |
| Relational Computing controller | 32/32 | 132 |

The controller saves 17.5% of requests relative to the naive scan, **and ties
the optimized conventional algorithm exactly**. This is not a runtime
comparison: exact model construction and planning themselves cost work,
and exhaustive finite search is not scalable. Ordinary short-circuiting
already achieves the same request count. The result illustrates a general
target-aware contract reproducing a specialized conventional policy rather
than inventing a replacement computational primitive.

A second exact control exercises the quantum-derived two-phase model using
an ambiguous readout, then a resolving one and then a conflicting one.
The controller explicitly records uncertainty and joint inconsistency.
It consumes four declared abstract queries across this synthetic sequence.

## 3. Real classical data: UCI Wine

The [full experiment and reproducible evidence](relational_classical_wine.md)
use 178 real chemical-analysis records, 13 attributes, fixed five-fold heldout
evaluation; three-way bins fitted on training data only. Every finite training
certificate independently replayed. Features read count acquisition requests
in an abstract cost model, not actual assay time, energy or money.

| Policy | Correct/total | Admitted | Mean attributes read |
| --- | ---: | ---: | ---: |
| Relational adaptive finite planner | 152/178 | 177 | 3.19 |
| Conventional categorical ID3 (same bins) | 162/178 | 178 | 2.64 |
| Conventional CART (same bins) | 166/178 | 178 | 3.33 |
| Conventional RBF SVM (same bins) | 170/178 | 178 | 13 |
| Conventional RBF SVM (raw) | 174/178 | 178 | 13 |

**The conventional ID3 tree wins on both held-out accuracy and average
feature cost.** The relational minimax training policy proves a finite
worst-case property, not generalization. Model certainty caused 25 wrong
admissions on 177 admitted heldout decisions. The evidence remains in the
repository rather than selecting a favorable metric.

## 4. Optional empirical calibration adapter

`relational_calibration.py` implements standard split-conformal label sets
using exact rational quantile ranks. This illustrates how a statistical
prediction backend can provide a different, explicitly conditional
admission contract: singleton, ambiguous or empty set. For n calibration
scores and alpha, select rank ceil((n+1)(1-alpha)); if that rank exceeds n,
use an unbounded threshold. The rank certificate is checked by replay.
For fixed train-only scoring and exchangeable calibration/test cases, standard
split conformal reasoning gives marginal set coverage of at least 1-alpha,
not a guarantee for every individual, conditional on singleton admission,
or under dataset/model shift. This is established methodology, not a new
theorem or an exact proof of a world fact.

A separate fixed 106/36/36 training/calibration/test split of **the same
Wine corpus** demonstrates the contract, with alpha=0.10, all 13 ternary
features read, train-only quantile bins, nearest training signature margin
versus multinomial logistic model. Reusing the known corpus is retrospective,
not a fresh external validation cohort; the threshold was rank-selected on
calibration only and not fitted to test labels.

| Method | Test label in prediction set | Singleton correct / singleton | Empty sets |
| --- | ---: | ---: | ---: |
| Relation-signature margin | 35/36 | 33/34 | 0 |
| Conventional logistic | 34/36 | 34/34 | 2 |

The conventional model had better observed singleton correctness; a larger
prediction set can improve coverage by refusing to force a label. This tiny
pilot is not evidence of definitive superiority or a measured 90% individual
confidence. The method's rank certificate is distinct from source truth and
from the exact finite completion certificate. No additional cost advantage is
claimed. See relational_calibration_result.json for splits, scores and rank
checks. Reproduce using the same source and dependencies as the Wine benchmark:
```sh
python3.12 relational_calibration.py /tmp/wine.data > /tmp/calibration_replay.json
```

## 5. Quantum computing: noisy measurement comparison

[Native quantum finite-shot comparison and certificate](https://github.com/Parveen117/quantum-classical-provisional/blob/master/native_relational_qc/relational_quantum_comparison_methodology.md)
extends the existing exact GHZ phase-recognition result. It generates
independent Bernoulli measurement outcomes from the actual exact native
expectations (local simulation, NOT measured physical hardware). Matched
policy inputs, common shot streams, candidate family, measurement pool and
maximum budgets. At the 128-copy cap, across 8,192 simulated in-family cases:

| Policy | Correct | Wrong | Conflict | Mean ideal copies |
| --- | ---: | ---: | ---: | ---: |
| Fixed balanced maximum likelihood (forced) | 8192 | 0 | 0 | 128.000 |
| Balanced + identical confidence gate | 8179 | 11 | 2 | 41.181 |
| Bayesian information gain + identical gate | 8184 | 6 | 2 | 46.474 |
| Relational completion + identical gate | 8179 | 11 | 2 | 40.192 |

Relational allocation reduces ideal copy use relative to the balanced matched
confidence policy by 2.40%; this is a simulated request-cost reduction,
not speed, energy or quantum advantage. Fixed likelihood has better observed
accuracy at higher cost. The Bayesian selector made fewer wrong admissions
at higher mean cost. The exact tail-rejection certificate bounds erroneous
exclusion conditionally on the family and independent-copy law only.

The negative control is critical: at cap 256, the relational policy assigned
an in-family label to **2036/2048 off-grid phase cases and 1562/2048 dephased
cases**, despite neither belonging to the eight-phase family. Exact model
confidence cannot establish adequacy; independent validation,
continuous/out-of-family hypotheses and calibrated noise are open.
Do not conflate simulated quantum experiments with physical QPU data.

## 6. Reproduction and next gate

From this directory:
```sh
python3.12 relational_computing.py
python3.12 relational_computing.py --json > /tmp/computing_replay.json
python3.12 -m unittest -v test_relational_computing test_relational_calibration
```

The reference task receipt includes the model, ordered events, exact
compatibility and target certificate. Results for classical data and quantum
simulation include input source pins, comparator counts, deterministic
replay and their separate assumption boundaries. The complete reference
implementation covers finite declared computations, not a general instruction
set, automatic model construction, distributed persistence, hardware
controller, autonomous learning or an independently tested model adequacy
system. New controls check budget, stale lease, altered/rehashed records,
conflict, source replay, conventional equivalence, quantile rank and statistical
abstention. Extend with independent heldout cohorts and predeclared uncertainty
models before changing claims of empirical accuracy or physical performance.

**Next validation stage:** [Model challenge: distinguishing answer correctness from model adequacy](MODEL_ADEQUACY.md).
