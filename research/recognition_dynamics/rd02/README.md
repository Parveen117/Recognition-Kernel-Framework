# RD-02 — Spectral recognition closure and delayed generalization

**20 December 2026.** RD-01's negative attention-model pilot is retained at its
source commit `6ad0593396e819b560e3fc2670a3ccc471799fb5`. RD-02 establishes a
finite spectral closure identity with exact controls, and observes a real
delayed-generalization transition in a small factored ReLU MLP. The proposed
early forecasting improvement **did not meet** its locked criterion. No
general neural law, transformer replication, GPT/Claude internal access,
production deployment or complete native lambda-carrier construction is claimed.

## What changed mathematically?

Read the full [written proof](rd02_exact.md). In the admitted finite output
chart, a tensor X(a,b,c) transforms by the two typed operand shifts

`(T_(r,s) X)(a,b,c) = X(a+r,b+s,c+r+s)`.

All indices are modulo p. The ordered source/word construction and endpoint
zero-specialization from [RD-01](../README.md) precede this chart; it does not
deduce a physical clock, metric, or full native carrier from neural weights.
The output action is task-declared, not a secretly learned neural coordinate
transformation.

The group-average projection Pi is orthogonal in the product row energy norm
(average over input pairs, sum over output coordinates). Its image consists
exactly of predictions depending on offset c-a-b.

**RD-02 closure-energy identity** (standard group averaging/Parseval applied
to Recognition Dynamics):

`mean_(r,s) ||T_(r,s) X - X||_r² = 2 ||X-Pi X||_r².`

In the 3D Fourier representation, the retained modes lie on the resonance
line (u,v,w)=(-w,-w,w) modulo p, so the discarded energy is exactly the
squared closure residual. For the two elementary generators and normalized
row energy R²,

`4 sin²(pi/p) R² <= E_gen <= 8 R².`

The lower constant is sharp. A correct anchor or orientation remains
essential: an oracle shifted by one wrong answer and a uniform output both
have zero closure residual; neither guarantees correct unique recognition.

Let gamma be the margin of the mean de-rotated prediction profile between
the true zero offset and its strongest competing offset. With gamma>0:

`fraction of wrong-or-tied rows <= min(1, 2 R²/gamma²).`

These exact relationships on a declared finite output carrier do not claim
novel Fourier theory or a universal law of learning. The full-grid bound,
when computed using all rows and known target shifts, certifies that observed
finite population only, not unseen inputs or correctness independent of the
declared task. A complete native lambda/compass lift is open.

[Exact certificate](rd02_exact_result.json): 97 rational tensors, 2,024 exact
cyclotomic character controls, 32 positive-margin cases (subset of the
tensor cases), exact counterexamples, and sharpness witnesses. Written proof
and finite checks are separate; no formal proof assistant or independent
external review.

## Calibration and locked learning evaluation

[Protocol](PROTOCOL.md) · [Model](rd02_model.py) · [Evaluator](rd02.py) ·
[All calibration runs](rd02_calibration.json) · [All evaluation runs](rd02_result.json).

The architecture is an adaptation of [Google PAIR, Do Machine Learning
Models Memorize or Generalize?](https://pair.withgoogle.com/explorables/grokking/):
factored tied-embedding ReLU MLP, no Fourier features supplied. It is smaller
and uses different settings, not a replication of the exact model. Compare
also Nanda et al., [Progress measures for grokking](https://arxiv.org/abs/2301.05217),
for mechanistic Fourier analysis of transformers. The source-informed MLP
rather than RD-01 attention was selected to produce a transition at tractable
CPU cost.

Calibration used one seed, six settings, diagnostic results only; three
weight decays across each of ReLU and square activations. Of those, .5 and
1.0 ReLU reached 98.39% and 100% diagnostic accuracy; weaker .1 reached 7.26%.
The square variants did not reach 90%. ReLU .5 was chosen for a longer delayed
transition and ReLU .1 as a same-architecture comparison. This is an explicitly
exploratory selection, not external preregistration. Source/protocol were
locked before evaluating seeds 101–108. A nonexecutable intervention comment
was clarified during evaluation; no protocol, feature, setting, code behavior,
or success threshold changed.

All 16 new-seed runs reached 100% training accuracy. Full fixed horizon:
12,000 updates per run, 61 checkpoint rows each. For each seed, both decay
settings have the same split and initialization. Unordered pairs are split
as units; no swapped-operand copy can leak into another split.

| Held-out test result | Decay .1 | Decay .5 |
|---|---:|---:|
| Runs meeting delayed generalization criterion | 0/8 | 8/8 |
| Mean final accuracy | 16.6946% | 97.9866% |
| Final accuracy range | 0–81.8792% | 95.9732–100% |
| First >=90% test, in updates | none | 2,600–8,200 |
| Mean final diagnostic closure TV | 0.822672 | 0.059402 |
| Mean final full-grid off-resonance row energy | 0.532909 | 0.013380 |
| Mean final full-grid orientation margin | 0.484919 | 0.976792 |

The second setting exhibited the declared delayed-generalization pattern;
accuracy varied smoothly or sharply across different seeds. Continuously
valued losses and diagnostics accompany binary accuracy. One low-decay run
reached 81.88% but no low-decay run reached 90%; do not call all weak-decay
models permanently non-generalizing. The finite budget is explicit.

Mean trajectory, stronger decay:

| Updates | Train accuracy | Test accuracy | Diagnostic closure TV | Full-grid off-resonance energy | Full-grid margin |
|---:|---:|---:|---:|---:|---:|
| 0 | 0.02803 | 0.04362 | 0.39852 | 0.02374 | -0.00110 |
| 200 | 1 | 0.00252 | 0.90708 | 0.48019 | 0.40160 |
| 1,000 | 1 | 0.03272 | 0.88851 | 0.49016 | 0.41667 |
| 2,000 | 1 | 0.19128 | 0.79942 | 0.42250 | 0.48917 |
| 4,000 | 1 | 0.67617 | 0.44332 | 0.18403 | 0.75837 |
| 6,000 | 1 | 0.93205 | 0.18012 | 0.04686 | 0.92078 |
| 8,000 | 1 | 0.96477 | 0.11228 | 0.02685 | 0.95387 |
| 12,000 | 1 | 0.97987 | 0.05940 | 0.01338 | 0.97679 |

Low off-resonance energy at initialization is not intelligence: the nearly
unoriented distribution has little useful margin. During memorization both
closure defects rise, then fall as useful generalization emerges. This is
a descriptive association rather than a universal dynamical law.

## Forecasting gate — mixed and not confirmed

Predict future test accuracy 600 updates ahead, leaving both runs of one
seed out at a time. Use only current training and fixed diagnostic data
from that seed (no full-grid or test metrics as inputs). Conventional ridge
includes ordinary losses, accuracy, confidence, weight norm, diagnostic
true-class mass, and Fourier concentration/entropy of both embedding and
effective input weights. The augmented ridge adds four relational features.
These Fourier baselines are simple spectral summaries, not a reproduction
of all Nanda et al. progress measures.

| Evaluation subset | Persistence MAE | Conventional MAE | Augmented MAE | Augmented wins |
|---|---:|---:|---:|---:|
| Early: train >=.95, diagnostic <=.8 (602 predictions) | .0421851 | .0375780 | .0384964 | 6/8 |
| All eligible (912 predictions) | .0332052 | .0318391 | .0306435 | 6/8 |

Full trajectory improved pooled MAE about 3.76%, but early-window MAE
**worsened** about 2.44% despite 6/8 wins; the large losses in two groups
matter. Both windows had to improve and meet the seed-win condition, and
eight new-seed groups rather than the overlapping checkpoints are the
units of replication. The support gate is NOT MET. No superiority or
predictive law of emergent intelligence is established. This is a
retrospective held-seed forecast, not universal or cross-task validation.

## Mechanistic intervention — not a hidden-circuit proof

At three fixed checkpoints we Fourier-decompose the effective token input
matrix X=E@A, remove one conjugate harmonic pair, and keep the effective
output matrix fixed. All 15 possible pair removals per checkpoint are
retained. At the final checkpoint of the stronger-decay runs:

- Raw mean test accuracy: 97.99%.
- Removing the highest-energy effective-input harmonic pair: 53.02%.
- Removing the closest-in-energy other pair: 52.77%.

The latter removed on average about 83.06% as much energy as the former,
so this is not an exactly matched-energy control. Both interventions
substantially disrupt behavior. It is causal for the implemented
intervention, not a complete mechanistic identification, and no special
privilege for the highest-energy frequency is established. A matched
random/rotation control and a family of tasks are future gates.

The logged whole-grid spectral comparison numerically verifies the group
projection/FFT identity and generator/margin inequalities for each of the
976 experimental checkpoints. The stronger setting's average final
whole-grid wrong-or-tied fraction is 0.9105%, below the mean of its
individual valid bounds (2.8593%). These are whole-grid quantities
including training and diagnostic rows, not test-only error guarantees.

## Replay

Python 3.12.16, NumPy 2.3.5 in the observed run; no external models/data.
Two gradient controls checked 30 sampled coordinates for each activation,
with absolute differences below 4.6e-11. Exact proof replay uses standard
library only. Numeric replay reruns every calibration or evaluation
trajectory with fixed seeds and tolerance 2e-7. It is intentionally slower
than a static digest check.

```sh
cd research/recognition_dynamics/rd02
python3.12 -B rd02_exact.py --verify rd02_exact_result.json
python3.12 -B rd02.py --calibrate --verify rd02_calibration.json
python3.12 -B rd02.py --verify rd02_result.json
```

Exact payload digest: `e7342c4d84f198a89d4cbd08f86a94f80d911ffd07eda55dd52eb1f2c9d9b09e`.

Calibration digest: `0932537d1e250c5c4d84675cdf705bb879b04cf7de2f56a57b26690bbc675ef6`.

Evaluation digest: `36dfef76a2383bcb3fa600c57c9dca8c94187f9d4b2c354dae42d6a289145079`.

## Next: RD-03

Construct an explicit coordinate-invariant recognition *flow*, distinguishing
(1) output closure, (2) externally justified orientation, (3) learned
internal mechanism, and (4) prediction before performance changes. Test on
noncyclic tasks where the Fourier resonance line above is unavailable,
with independent anchors, matched intervention budgets, non-generalizing
runs and prospective task/seed holdouts. A complete native carrier lift
and a predictive relation law that outperforms established methods remain
open. Do not modify frozen RD-01 or RD-02 results to manufacture progress.
