# Mathematics as a source of intelligence — WG-01: a certified next observation

**22 December 2026 · finite operational milestone.** Instead of asking AI or a
human to try every available experimental question, ask which missing distinction
the mathematics proves must be acquired. This milestone gives a sufficient
condition for selecting the next observation without losing the exact optimum.
It is an extension of the [Recognition Completion adapter](RECOGNITION_COMPLETION.md)
and its source question in [MR-04](../../theorum/morphic_recognition/04_future_complete_linear_recognition.md)
(fixed source parent [5d6a503](https://github.com/Parveen117/Recognition-Kernel-Framework/commit/5d6a503e6815ee1b99a66d8bd69f75dcf79fa47f)).
MR-04 is a linear future-response/Smriti theorem; WG-01 is a discrete
decision-tree lemma, not an identification of the two or a claim of priority
over decision-tree reduction methods.

## 1. Declared finite carrier and the recognition residue

The declared carrier consists of the full finite candidate table X, target T,
a set P of deterministic, total, nonintervening readouts E_p, positive integer
query costs c_p, and previous observations. A compatible set C is obtained by
filtering X by those observations. The observable projection can be equal for
different worlds. We retain the underlying candidate table rather than equating
those worlds. The target-relevant residue is the set of opposite-target pairs in C.

This is a fixed-world, noiseless specialization of the recognition question.
The observation history can be reduced to its distinct labels and readings
because observations are deterministic and do not change the world: any order
with the same consistent readings filters to the same C. This is not asserted
for dynamical or noncommuting actions, and the full native lambda/compass carrier,
general action composition, and physical realization are not constructed here.
Zero specialization (no previous observations) gives C = X and the same rule
on the declared full finite table; no metric or physical time is assumed.

For each opposite-target pair x,y in C define its separator set

    S(x,y) = {p in P : E_p(x) != E_p(y)}.

An already observed probe is constant on C, so cannot occur in such a set.
If C is empty, report inconsistency; if the target is constant, conclude it; if
any opposite-target pair has an empty separator set, no policy can resolve the
target and the pair is an irreducible witness.

## 2. WG-01 — universally compulsory cut lemma

For each x in C let

    U(x) = {p : there exists y in C with T(y) != T(x) and S(x,y) = {p}}.
    U(C) = intersection of U(x) over x in C.

**Lemma (proved under the above hypotheses).** If the target is unresolved,
separable and p belongs to U(C), an exact minimax-optimal observation policy
exists that queries p first. Hence it is sufficient to consider just that first
probe when computing the optimal worst-case cost.

**Proof.** For every x there is an opposing witness y for which every probe
other than p has the same reading. A correct deterministic adaptive policy
must query p on the path for x: otherwise y follows exactly the same path and
gets the same terminal target, a contradiction. Thus every feasible policy
queries p on every compatible world path. Take an optimal policy (one exists
among finite nonrepeating probe trees). Query p at the root and, for its
recorded value, replay the original policy, bypassing its eventual p node and
selecting the branch of that value. Each world receives exactly its previous
target, with the same path cost after moving the single p query forward.
Accordingly the restricted optimum is at most the unrestricted optimum; the
reverse inequality follows because restricted policies are feasible policies.
Equality follows. QED.

When U(C) contains several probes, any can be first without increasing the
optimum; the implementation selects the cheapest and then the lexical first.
When U(C) is empty, this sufficient condition does not settle the next action:
fall back to the full exact minimax recurrence. An empty U(C) is not proof that
no optimal first probe is mathematically identifiable by some other theorem.

## 3. Exact evidence and conventional comparison

The comparator is a memoized exhaustive minimax decision-tree search keyed by
the canonical compatible candidate set, with constant probes discarded. Both
methods use the same costs, carrier, target and impossibility preflight; it
does not include the singleton-witness pruning rule. A conventional solver
equipped with precisely this rule can reproduce the guided algorithm. No
general speedup over all classical methods is claimed.

| Declared synthetic case | Identical optimum cost | Baseline splitting alternatives | WG-01 splitting alternatives | Baseline / guided cached states |
|---|---:|---:|---:|---:|
| Parity, 4 probes / 16 worlds | 7 | 108 | 15 | 81 / 31 |
| Parity, 6 probes / 64 worlds | 12 | 1458 | 63 | 729 / 127 |
| Parity, 7 probes / 128 worlds | 13 | 5103 | 127 | 2187 / 255 |
| Conditional route (no universal root cut) | 3 | 9 | 9 | 10 / 10 |
| Redundant separators | 1 | 2 | 2 | 3 / 3 |
| Complementary readout (abstract X/Z labels) | 2 | 1 | 1 | 3 / 3 |

On the seven-probe deliberately structured stress case, all seven probes are
compulsory (each bit has an opposing world that differs in that bit only).
WG-01 avoids 4976/5103 splitting alternatives. This is not a measured overall
speed or energy reduction. Baseline/guided partition row readings are
113792/896; the guided method additionally performs 28672 separator-reading
comparisons and 8128 opposing-pair witness checks. These are heterogeneous
operation counts, not interchangeable units of energy or elapsed time.

Three additional fixed cases exercise irreducibility, inconsistency and an
already-resolved target. The deterministic generated suite (128 synthetic
tables, seed 20261222) has 66 planned, 24 resolved, 35 irreducible and 3
inconsistent cases. Exact status and costs agree on all 137 cases. Across the
128 generated cases baseline/guided splitting alternatives are 1052/1044,
cached states 891/889 and partition row readings 5796/5203. The guided
method additionally performs 1437 separator-reading comparisons and 1103
witness-pair checks; it may lose in total computation on these small cases.
The compiler does not claim a learned predictive advantage or real-data
generalization from these synthetic controls.

## 4. Replay and independent checks

From the repository root, with Python 3.12:

```sh
python3.12 applications/external_benchmarks/witness_guided_planning.py --verify applications/external_benchmarks/witness_guided_certificate.json
python3.12 -m unittest discover -s applications/external_benchmarks -p test_witness_guided_planning.py -v
```

[Implementation](witness_guided_planning.py) ·
[Exact certificate](witness_guided_certificate.json) ·
[Independent budget-feasibility and witness controls](test_witness_guided_planning.py).

The certificate binds the script, source parent, generated input digests,
all per-case integer results and separate overhead counts. Replay rebuilds
the full certificate and checks every feasible policy path on every compatible
world. The separate tests check feasibility at the stated cost and
infeasibility below it, witness validity, fallback and corruption detection.
Python 3.12.16 local verification passed; proof above establishes the lemma
under its stated hypotheses, not a universal proof obtained from finite tests.

## 5. Discovery path

The intended next step is to use mathematical residue/witness structure to
choose which real measurement, observation or proof subproblem to attempt.
The immediate open gates are noisy observations, uncertain probe models,
time-dependent actions and amortized witness indexing; test these against
strong matched adaptive and active-learning comparators, including total
runtime and energy only if instrumented. The present milestone supplies an
exact route-selection primitive for future learning agents, not a claim that
the framework has discovered or certified unknown laws of nature.
