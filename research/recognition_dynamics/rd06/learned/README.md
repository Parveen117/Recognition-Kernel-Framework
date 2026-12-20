# Learned sensor controls — RD-06

A separate deliberately synthetic trained sensor-bank experiment. Four raw
continuous coordinates contain a selector, two branch values, and a persistent
calibration sign. The target is the selected branch sign. A dense NumPy MLP
learns four declared sensor relations from independent continuous samples;
the adaptive gate then plans against its quantized readings on a held finite
codebook. Sensor relations and the target are **declared**, not discovered
from unlabeled data. See the frozen [protocol](PROTOCOL.md), [runner](run.py)
and [full result](result.json).

Three seeds (201–203), 4,096 training points and 1,024 independent continuous
test points each; 32 disjoint finite candidate prototypes per seed. All
trained sensor sign accuracies were 100% on the test and held codebook;
test RMSE was 0.01165–0.01261. A finite table of quantized trained responses,
not a real-world continuous field, is the forward model for exact planning.
Sensor measurements cost (1,1,2,2). The error bound is 0.25, applied to each
scalar reading independently, and the calibration source identity persists.

| Measure | Each seed | Pooled |
|---|---:|---:|
| Exact optimal adaptive worst-case cost | 4 | 4 per seed |
| Exact minimum fixed bank cost | 6 | 6 per seed |
| Greedy target-pair worst-case cost | 4 | 4 per seed |
| Correct modeled-center responses | 32/32 | 96/96 |
| Correct ideal-center responses, source retained | 32/32 | 96/96 |
| Budget 3: safe refusals, conservative complete-policy gate | 32/32 | 96/96 |
| Error bound 1: safe refusals | 32/32 | 96/96 |
| Wrong calibration (assume s=+1): correct | 16/32 | 48/96 |
| Wrong calibration (assume s=+1): wrong | 16/32 | 48/96 |
| Wrong calibration (assume s=+1): refusal | 0/32 | 0/96 |

Exact adaptive cost saves one third over the optimal fixed bank: read
the selector, calibration, selected branch; the fixed bank must afford
both branches. The greedy baseline ties the optimum here. Thus this
experiment does **not** establish a greedy disadvantage. Endpoint/midpoint
posterior enumeration exhausts the possible real reply regions of the
quantized bounded-error table. The finite policy audits return 13, 36,
24 terminal branch regions (seeds respectively), all with worst cost 4;
they do not represent independent statistical trials.

The full finite model also contains every ideal-center teaching-label
measurement within its declared noise radius. Restricting it to a
wrongly calibrated source nevertheless yields consistent wrong answers:
no contradiction need be visible. Refusal is conditional on the admitted
candidate model and uncertainty, not a universal OOD detector.
The trial is neither real-world sensor validation, a transformer test,
nor evidence of a universal law.

Replay with Python 3.12 and NumPy in the declared environment:

    python3.12 -IB research/recognition_dynamics/rd06/learned/run.py --check

PASS verified against frozen result; no earlier RD result modified.
