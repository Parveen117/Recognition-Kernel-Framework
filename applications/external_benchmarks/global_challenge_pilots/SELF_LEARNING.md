# Recognition Self-Learning Programme — from evidence to adaptive relations

**A framework that learns which relations work, retains the experience and carries it forward.**

The vision is an adaptive recognition system which starts with a minimal reading,
encounters real observations, learns from the difference between predicted and
actual outcomes, and progressively recognizes the conditions under which a
relation is useful. The goal is transferable intelligence for climate, energy,
food, water, AI and other global challenges: learning that remains inspectable
and reproducible.

This first trained contextual-learning stage extends the
[Recognition Operations learning workbench](../../recognition_ops/ADAPTIVE_LEARNING.md)
and the [prospective outcome registration workflow](../../recognition_ops/PROSPECTIVE_LEARNING.md).
It preserves the [previous five-archive benchmark](README.md) unchanged and
adds independent historical archives for German daily electricity demand and
Melbourne daily minimum temperature. Those are new to this campaign; earlier
archive holdouts are explicitly revisited comparisons.

**Continuation:** [Transferable recognition relations](TRANSFER_LEARNING.md) evaluates dimensionless German-trained reliability states on Victoria and Spain demand archives, including cold-start and adaptive transfer comparisons. This stage preserves the original learning certificate.

## A first strong signal: learning the rhythm of the power grid

Real Open Power System Data German electricity consumption, 2006–2017
(pinned [archive and protocol](learning_manifest.json)), with 2015–2017 as
the retained chronological holdout. All **1,096 / 1,096** daily targets paired.

| Predictor | Holdout MAE (GWh/day) |
|---|---:|
| Zero-reading/persistence | 102.22358 |
| Conventional weekly seasonal forecast, selected on development | 49.23446 |
| Conventional global adaptive expert selection, same eight forecasts | 48.13916 |
| Context learner, cold reliability state at holdout start; updates online | 51.00249 |
| Context learner, 25% of pre-holdout history (821 matured outcomes), frozen | 47.07024 |
| Context learner, 50% (1,643 matured outcomes), frozen | 35.97440 |
| Context learner, 100% (3,286 matured outcomes), frozen | **34.62313** |
| Context learner with continued sequential learning | **34.82555** |

The continuing learner is **65.93% lower than persistence, 29.27% lower than the
selected weekly conventional forecast, and 27.66% lower than the global adaptive
selector**. The full frozen checkpoint is 26.44% lower than the quarter-history
checkpoint. This is an actual learning-curve signal across fixed chronological
checkpoints, not an estimate of what an artificial number of training hours
might achieve. The global selector sees the same prior observations and experts;
the contextual selector learns different reliability histories by observed
calendar phase. The selected frozen full checkpoint and continuing model are
both preserved.

This is daily demand forecasting, not a fault/outage predictor or grid-control
deployment. Its research opportunity is useful precisely because the objective
is measurable with independently available observations.

## Cross-domain learning record

Seven hash-pinned archives, ten series, **14,386 / 14,607** paired holdout targets.
There are **69,788** matured outcome updates across the ten final contextual
learning states (counted per series), including their training, development and
sequential holdout experience; the development configuration search executes
**1,329,936** learner-update events, including repeated passes over the same
records. These are not that many independent observations.

Lower loss is better. All columns score the same paired targets. The online
context model and the global model are selected on development only. Earlier
benchmark archives are considered revisited evaluations; the two new archives
were not used for the preceding benchmark.

| Archive / series | Metric | Paired/planned | Persistence | Selected static | Global online | Context cold online | Context trained + online |
|---|---|---:|---:|---:|---:|---:|---:|
| Beijing PM2.5 | MAE | 8,566/8,760 | 67.26500 | 68.29479 | 69.89708 | 67.73567 | 67.10536 |
| Petrignano P24 | MAE | 899/912 | 0.10274 | 0.10274 | 0.10279 | 0.10347 | 0.10078 |
| Petrignano P25 | MAE | 899/912 | 0.05218 | 0.05218 | 0.05275 | 0.05731 | 0.05245 |
| VIX close | MAE | 1,787/1,787 | 1.20095 | 1.20095 | 1.21730 | 1.28397 | 1.21779 |
| Seattle heavy-rain proxy | Brier | 365/365 | 0.10959 | 0.08033 | 0.08582 | 0.08702 | 0.08123 |
| Wheat India | MAE | 15/15 | 4345.53 | 6381.60 | 4984.20 | 4767.59 | 5205.07 |
| Wheat United States | MAE | 15/15 | 4282.67 | 4539.40 | 4170.34 | 4328.49 | 3983.28 |
| Wheat Australia | MAE | 15/15 | 6418.53 | 6544.93 | 7956.11 | 7936.50 | 8195.50 |
| **Germany power** (new) | MAE | **1,096/1,096** | 102.22358 | 49.23446 | 48.13916 | 51.00249 | **34.82555** |
| **Melbourne temperature** (new) | MAE | 729/730 | 1.95514 | 1.88766 | **1.83338** | 1.83349 | 1.83492 |

Wheat loss is thousand metric tonnes, groundwater retains archive depth units,
VIX index points, PM2.5 µg/m³, power GWh/day, temperature degrees Celsius, and
Brier is dimensionless. Do not average these losses across units. Continuation
outperforms cold-start reliability on seven of ten series; the context model
beats the selected static forecast on six. The different patterns are useful
feedback: some domains benefit from local context, others currently benefit
from a simpler relation or global learning. They motivate independent prospective
tests, new features and higher-capacity relation learning rather than a universal
forecasting claim.

## Operation: retain, learn, recognize, resume

Let an issued target at position t have only the observations available
through origin i=t-h. A typed event contains its origin, future target index,
trend relation derived from past observations, calendar phase of the origin,
all eight expert readings, and a later outcome when it becomes available.
The relation carrier admits global, trend, phase, and joint scopes; a
learned state is a vector of retained per-expert losses, counts and conditional
loss records. Missing outcomes never become zero or a training event.

For each expert e and completed pair its declared MAE or squared event error
L_e is incorporated as an integer fixed-point moving loss:

    G_e <- round_even(((100-a) G_e+a L_e)/100)
    C_(r,e) <- round_even(((100-a) C_(r,e)+a L_e)/100)

where the first observation initializes each corresponding state and the
context key r uses only readings available at the issue origin. In an admitted
relation with n completed pairs, the conditional score is

    R_(r,e) = round_even((16 G_e+n C_(r,e))/(16+n)).

Absent a learned relation, use the global score. Rank by (score, fixed expert
order); the selected relation predicts using the single best expert or the
weighted 4:2:1 blend of the three best. The zero-read specialization of the
prediction map is exact: with strength s,

    P_s = P_persistence + round_even(s (P_selected-P_persistence)/100)
    P_0 = P_persistence.

Complementary records of the unselected forecasts remain in the carrier.
This is a finite ordered-history adapter built from conventional exponential
smoothing and contextual expert ranking, not an identification of a scalar
learning rate with the full native operator space. The next research step is
learning richer relation types and testing transfer across distinct sites.

The eight experts are persistence, trailing means (3 and 7), horizon drift,
level EWMAs (20%, 50%), and short/long seasonal lags. A missing seasonal
reading backs off to persistence. All share the same information and origin
boundary. Six static-family adaptive configurations (three loss rates, two
ensemble sizes) are evaluated in global mode; 18 contextual configurations
use the same grid over three relation modes. The additional context selection
budget is explicit in the certificate. The strongest static expert is also
selected on development. None is selected using holdout outcomes. Development
targets overlapping the first holdout issue boundary are purged, including
the 24-hour-ahead PM2.5 case.

Training checkpoints at 25%, 50% and 100% are taken by chronological origin
position before the holdout; the exact matured-outcome count is stored.
These frozen states learn no subsequent outcomes. The continued model learns
only outcomes mature at each issue origin, while the cold model resumes with
no learned reliability state (but the same forecast experts and reading
history). Every comparison has the same planned cohort and records missing
origins and missing outcomes. The protocol is retrospective and assumes
archived observations are available at their recorded index; it does not
substitute for source-authenticated issue/availability times in the live
prospective service.

## Executable Python certificate and trained checkpoints

Python 3.12 standard library; obtain the five original archive files and two
new exact files from the pinned manifests, using the specified filenames. Raw
archives are not redistributed.

```sh
cd applications/external_benchmarks/global_challenge_pilots
python3.12 -B -m unittest -v test_self_learning
python3.12 -B self_learning.py verify --data /absolute/path/to/pilot-data
python3.12 -B self_learning.py train --data /absolute/path/to/pilot-data --certificate /tmp/learning-replay.json
python3.12 -B self_learning.py shadow --data /absolute/path/to/pilot-data --dataset power --series Consumption
```

[The trained certificate](learning_certificate.json) contains all exact loss
numerators and denominators, maturity counts, development-only configuration
scores, immutable source pins, full checkpoint states, record digests and the
runner digest. The replay recomputes and checks all of these. The shadow
command verifies the certificate, restores the trained checkpoint without
reinitializing reliability, learns any remaining matured observations and emits
an archive-only next estimate. No forecast is committed to a live service.

Local execution on Python 3.12.16: seven focused controls passed; the training run completed in 14.664 seconds (14.486 seconds CPU), and the verified restore/continuation command completed in 13.976 seconds. Training work is reported by matured updates rather than wall-clock duration. Repeating a calendar history for hours without new information is not the training objective.

**Research aim:** continue the journey from observing and correcting,
to recognizing which relation works, to discovering higher-order conditional
structure. Use further independent datasets and prospectively registered
outcomes to measure improvements. The aim is learning from evidence rather
than learning from assertions.
