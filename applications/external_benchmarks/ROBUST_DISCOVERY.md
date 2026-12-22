# WG-02 — mathematics-guided discovery under bounded observation uncertainty

**22 December 2026 · exact finite operational milestone.** A learning agent
maintains the set of still-compatible explanations, and mathematics determines
which missing observation is compulsory when it can. Unlike
[WG-01](WITNESS_GUIDED_PLANNING.md), a world can admit several readouts of one
probe. We derive an exact criterion for **every correct policy to require a
particular next-or-later observation on every feasible path**, then prove that
such an observation may be moved to the front without sacrificing minimax cost.
Source parent [2c1751e](https://github.com/Parveen117/Recognition-Kernel-Framework/commit/2c1751e576914fc85d40783b0bdcb141a0f14b75);
WG-01's proof and certificate remain unchanged. The finite construction extends
the [Recognition Completion](RECOGNITION_COMPLETION.md) question originating
from [MR-04](../../theorum/morphic_recognition/04_future_complete_linear_recognition.md);
it does not identify MR-04's linear model with this finite observation model.
No priority claim about decision trees, robust planning or set-membership learning.

## 1. Carrier and observation composition

Declare a finite table X of worlds, target T on X, finite single-use probe
labels P, strictly positive integer query costs c, and nonempty finite readout
sets A_p(x). For each fixed x, the admissible complete response vectors are
exactly the Cartesian product of the A_p(x). This rectangular support is an
assumption about possible observations, not probabilistic independence or a
claim about real sensors. Observing a probe does not change x; queries are
nonintervening and their results are retained in ordered history h. The compatible
set C(h) consists of all x supporting every recorded reading; the remaining
probes R are P minus their used labels. The recognition residue is the set of
opposite-target pairs in C. An update by (p,v) filters C to the worlds with
v in A_p(x), removes p from R, and appends (p,v) to h. These named cuts compose
as ordered filters; for this fixed-world adapter, filtering by a consistent
sequence yields the same set as filtering by its set of constraints. Retaining
history is separate from the sufficient planning state (C,R).

The model cannot infer an undeclared world or learn calibrated probe support
by itself. No physical metric, clock, stochastic likelihood, intervention or
full native lambda/compass operator carrier is constructed. The uncertainty-free
specialization sets A_p(x) = {E_p(x)}. Filtering, target projection, impossibility
and the compulsory criterion below specialize exactly to WG-01; previously used
probes in that model are constant on C and need not appear in its state key.
This is a finite adapter compatibility result, not a full-carrier derivation.

If C is empty return inconsistency; if T(C) is a singleton return that target.
Otherwise an opposing pair x,y with A_p(x) intersect A_p(y) nonempty for every
remaining p is an irreducible witness: choose one shared reading per probe.
Rectangularity makes that whole response vector possible for both worlds,
which defeats every correct adaptive decision tree. Conversely if every
opposing pair has some disjoint readout sets among R, querying all remaining
probes suffices. This proves the separability test, including a replayable
common trace in the failure case.

## 2. WG-02 theorem — exact compulsory observation via collective cover

Assume C is unresolved and separable. For each p in R define the language
of possible complete responses without p:

    L_{-p}(x) = product of A_q(x) over q in R minus {p}.

The product retains named coordinates; an empty product has one empty trace.
The following statements are equivalent:

1. Every correct finite adaptive policy on C queries p on every feasible path.
2. Every possible complete trace using R minus {p} is target-ambiguous.
3. For each x, L_{-p}(x) is contained in the union of L_{-p}(y) over all
   opposing worlds y in C.

**Proof.** Statements 2 and 3 are precisely the same coverage condition:
each feasible trace supported by x is also supported by some opposing y.
If condition 2 holds, a policy that terminates without p on a feasible partial
trace can extend that trace (by rectangularity) to a full trace without p.
It is compatible with opposite targets, so the terminal conclusion could not
have been correct. Conversely, if condition 2 fails, query all of R minus
{p} in a fixed order. On any target-resolving trace stop. On ambiguous traces,
query p; separability proves that the resulting complete trace resolves the
target. This is a correct policy with at least one path omitting p, proving
the contrapositive of statement 1. QED.

**Optimal-first corollary.** Under the equivalent conditions, take any
minimax-optimal correct policy and query p first. Replay the policy without
using that reading until its original p node, then follow the branch of the
recorded value. Every possible full response vector originally queried p
exactly once. Rectangular support and nonintervention make the same vector
feasible in the reordered policy; every response vector therefore reaches
its original target and pays the same path cost. Restricted and unrestricted
minimax optima coincide. The condition characterizes universal compulsion,
not every possible optimal-first action.

A cheap sufficient check for condition 3 is a single opposing witness for
each x with A_q(x) contained in A_q(y) for every q other than p. Separability
implies the p sets are disjoint for that pair. Different x may have different
witnesses. Collective cover is strictly stronger: one x allowing q=0 or q=1
can be covered by two opposing worlds, one per q outcome, even when neither
opponent alone covers its language. At zero uncertainty each language has one
vector. The collective condition then reduces to the singleton-separator
criterion of WG-01 exactly.

**Why pairwise overlap alone fails:** in the explicit four-world
[negative control](robust_discovery.py), p costs 2, q costs 1, r costs 3.
Every world has an opposing witness sharing a possible reading on the other
probes and disjoint on p, yet forcing p first raises worst-case cost from 4
to 5. The correct policy starts with q, then conditionally selects p or r.
A shared possible reading is not a universal witness for all possible
histories. This control is deliberately invalid as a planning rule.

## 3. Implemented learning loop and measured evidence

The guided solver first seeks a directional single-witness certificate,
then tests the collective cover by recursively filtering on all possible
readouts without the prospective probe. If neither establishes a compulsory
cut, it performs the full exact minimax recurrence. Both planners omit any
first probe with a possible full-population outcome: the policy in that
outcome must still resolve the original population with fewer available
probes, so can be used directly, eliminating the positive first cost.
Both memoize identical (compatible set, remaining probes) states, use the
same full-coverage success condition and identical declared costs. The
conventional comparator is an exact robust minimax planner without the WG-02
compulsion shortcut; adding the same mathematical shortcut to a conventional
implementation would reproduce it.

| Synthetic finite model | Identical optimum | Conventional splitting alternatives | WG-02 splitting alternatives |
|---|---:|---:|---:|
| Bounded parity, 3 probes | 6 | 27 | 7 |
| Bounded parity, 5 probes | 9 | 405 | 31 |
| Bounded parity, 6 probes | 12 | 1458 | 63 |
| Collective cover | 3 | 4 | 1 |
| Overlap counterexample | 4 | 11 | 11 |
| Ambiguous erasure | 3 | 1 | 1 |

The six-probe parity case has 64 worlds and two admitted readouts per bit
value; readout sets are variable but disjoint between the two bit values.
Its 1395/1458 reduction in splitting alternatives is a deliberately structured
stress result, not general noisy-data speedup. Cached policy states are
729 versus 127, partition memberships 24576 versus 768; guided overhead
includes 2304 directional subset checks (additional loop/disjoint checks
are not counted), zero collective-cover states. Both policies replay all
4096 possible terminal branches.

Across 96 independently generated synthetic tables (seed 20261223), results
match exactly: 49 planned, 16 resolved, 31 irreducible, 0 inconsistent.
Conventional/guided splitting alternatives are 445/437; states 1018/998;
partition memberships 2302/2231. The guided method additionally evaluates
584 directional subset conditions, 789 cover states and 2140 cover
memberships; these heterogeneous counts do **not** establish a total-compute
advantage. Ten fixed cases plus 96 generated cases match exact status and cost
(106/106). Separately, 137 singleton-readout WG-01 inputs recover its exact
status, minimax cost and root compulsory-choice result.

**Observation-conditioned learning example.** In the overlap control the
initial compatible set has four worlds, target 0 or 1, optimum remaining
cost 4. The policy requests q. If the acquired response is "hard" it retains
two worlds and requests r at cost 3. After r=0 just one world remains and the
target is 0; additional cost is zero. If instead q=e0, the mathematics selects
p (cost 2). An out-of-model q response empties the set and returns inconsistency
rather than fabricating a new target. This is online evidence-conditioned
state learning/planning, **not model-parameter self-training**.

## 4. Exact replay

From repository root with Python 3.12:

```sh
python3.12 applications/external_benchmarks/robust_discovery.py --verify applications/external_benchmarks/robust_discovery_certificate.json
python3.12 -m unittest discover -s applications/external_benchmarks -p test_robust_discovery.py -v
```

[Implementation](robust_discovery.py) · [Exact result](robust_discovery_certificate.json)
· [Independent checks](test_robust_discovery.py).

Both policies replay every feasible branch; separate tests check budget
feasibility and infeasibility below the optimum, independently enumerate the
complete trace languages to check the chosen compulsory root, test the
WG-01 specialization, both overlap and collective controls, online learning
traces and certificate mutation. All five tests and exact replay passed under
Python 3.12.16. Neither the checks nor the proof establish calibration of
readout supports on external measurements.

## 5. Next research gate: learn the model of observation itself

Use separately frozen real-data training/calibration and untouched evaluation
to estimate admissible support, track both observed coverage and target
accuracy, and compare total measurement effort against matched robust and
statistical active-learning baselines. When reality contradicts the declared
carrier, first expose the unsupported reading and revise on training evidence,
then freeze the new model and test again. Correlated or repeated observations,
dynamic actions and probabilistic risk require explicitly new hypotheses.
There is no physical hardware, field-data accuracy, measured wall-time or
energy claim in this milestone. The scientific opportunity is a closed loop
where mathematics diagnoses what information is missing and guides acquisition,
rather than assuming that more undirected computation will resolve the residue.
