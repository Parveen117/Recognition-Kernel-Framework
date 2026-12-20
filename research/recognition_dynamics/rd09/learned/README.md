# RD-09 calibration experiment — learn the required target, not necessarily the entire law

## Question and admission

Can a self-calibrating observer select which known reference to measure
after an ambiguous held-target reading, rather than identify every source
parameter first? This is a synthetic **finite catalogue** exercise, not
neural-network training, inference of an unrestricted interaction form,
real hardware or GPT/Claude evaluation.

The unknown persistent law is gain/offset (g,h) with 4 x 5 admitted
values; the hidden held target w has four possible values. The observer
sees y = g w + h with bounded scalar error, not w. Four independently
admitted, equal-cost known reference probes measure g, h, g+h, g-h.
The target is sign(w). Source identities and held magnitudes remain
distinct in the compatible set. Exact posterior filtering and recognition
are based on the same declared catalogue for every policy, and no true
world labels are revealed when selecting a query. The held reading is
free common information; costs are *additional reference measurements*.
See the [fixed protocol](PROTOCOL.md), [exact runner](run.py) and
[frozen full result](result.json).

## Exact guaranteed coverage over all feasible real replies

The model parameter/target catalogue contains 80 worlds. Each action
reply has a closed interval; enumerate every distinct posterior induced
by endpoints and adjacent midpoints. A world counts as guaranteed only
if **all** its feasible held and calibration reply paths recognize the
target. Thus these are robust finite-population counts—not a random
trial rate or a probability guarantee outside the law class.

| Declared noise eta | Target-aware adaptive, budget 1 | Target-pair greedy, budget 1 | Best fixed, budget 1 | Best fixed, budget 2 |
| --- | ---: | ---: | ---: | ---: |
| 1/5 | 80/80 | 80/80 | 72/80 | 80/80 |
| 3/5 | 46/80 | 46/80 | 36/80 | 64/80 |

At eta=1/5 the single-query adaptive policy chooses g+h when the
held center is -1, 0 or 1; g otherwise. The sensor output levels are
integers, distinct centers' radius-1/5 intervals do not overlap. No
predeclared fixed one-query bank identifies all 80 worlds (all four
checked; all six fixed two-query banks identify all). The exact adaptive
guarantee therefore requires one additional reference reading versus
two for the minimum guaranteed-full-coverage fixed bank. The same
comparison at eta=3/5 has overlapping intervals: budget-one robust
coverage is 46/80 rather than 80/80. The greedy target-pair comparator
ties the target-aware planner at both noise levels: **no superiority
over that adaptive comparator** is established.

## Boundary/center held-trial replay

Each held world is crossed with every {-eta,0,+eta} choice of errors
on the held and each reference reading. This is a deterministic finite
stress sweep (720 single-reference or 2,160 two-reference trials),
not independent statistical observations and not the all-real-reply
guarantee above. Least squares estimates g,h from **exactly the same**
queried reference readings, using minimum-norm fitting for one
reference and exact two-row solve otherwise; it then signs (y-hhat)/ghat,
refusing if the estimate is undefined or zero. It does not receive an
unmatched extra reference or a known true gain.

At nominal eta=1/5:

| Method (observations matched for each row) | Exact gate correct / wrong / refuse | Same observations LS correct / wrong / refuse |
| --- | ---: | ---: |
| Target-aware one reference | 720 / 0 / 0 | 662 / 40 / 18 |
| Greedy one reference | 720 / 0 / 0 | 662 / 40 / 18 |
| Best fixed one reference (g+h) | 648 / 0 / 72 | 566 / 106 / 48 |
| Best fixed two references (g,h) | 2,160 / 0 / 0 | 2,160 / 0 / 0 |

The adaptive exact gate identifies a unique source law in only 270/720
trials. In the other **450/720**, more than one source law is still
compatible but all agree on the target sign. Mean number of compatible
laws falls from 77/10 to 9/5; target agreement can precede full
parameter identification. Best fixed single selector actually leaves
fewer compatible laws on average (3/2) but recognizes fewer target
signs. Thus smaller uncertainty about the source law is not equivalent
to greater target recognition. The one-row LS baseline is point
estimation of two coefficients and not certified; two independent
references recover the full source within the declared stress test.

At correctly declared eta=3/5: adaptive gate 640 correct, 0 wrong,
80 refused, while its same-observation LS baseline yields 642 correct,
56 wrong, 22 refused. Fixed one gate 452/0/268 and fixed two 2,112/0/48.
The 640/720 boundary stress coverage is **not** a 640/720 worst-case
rate: all-real-reply guarantees were given separately above.

## Source/changing-law misspecification

Hold the model, gate and primary calibration policy fixed; do not
quietly expand the model after seeing a held test failure.

| Negative control | Exact gate correct / wrong / refuse | Same observations LS correct / wrong / refuse |
| --- | ---: | ---: |
| True eta=3/5, declared eta=1/5 | 80 / 0 / 640 | 218 / 16 / 486 |
| Actual g in {-3,3}, absent from catalogue | 18 / 0 / 342 | 288 / 0 / 72 |
| Hidden held-only term +w², unchanged reference law | 360 / 171 / 189 | 399 / 192 / 129 |

The third case is the key adverse control: the familiar references do
not sense a hidden nonlinearity specific to the held interaction and
**171 incorrect answers are nevertheless admitted** by the exact gate
of the wrong model. Its internal certificate is not false as a statement
about its declared compatible set, but that set excludes the true law.
Conversely those finite stress controls with no admitted wrong results
do not establish out-of-class safety. Unknown source dynamics, errors,
choice of probes and correct alignment between known reference and held
interaction remain independent requirements.

## Replay

From the repository root (Python 3.12, standard library only):

```sh
python3.12 -IB research/recognition_dynamics/rd09/learned/run.py --check
```

The frozen result binds the protocol and code SHA-256. All computations
use exact rational arithmetic; no seed, least-squares library, fitted
threshold or random split. All the listed controls were retained.
