# RD-06 — Adaptive recognition and selective cost

20 December 2026 · research draft, continuation of [RD-05](../rd05/THEOREM.md)
at `356179f75da4a59b5415dde6415d63be4fda8280`.

**Question:** How should the observer select the next admissible cut, given
remaining source-worlds, target conflict, observation cost and uncertainty?

## Written results

See [theorem and proofs](THEOREM.md). Within a finite static persistent
world model with independent adversarial bounded reply sets and declared
positive acquisition costs:

- T1: guaranteed fixed bank cost is a target-pair transversal.
- T2: exact adaptive minimax cost over strict candidate subsets; finite
  guarantee iff every opposing-target pair has a separating action.
  Per-world certificate cost is only a lower bound; two-bit certificates
  can still require worst-case four-query policies.
- Greedy selection is not globally optimal (weighted example: 4 versus
  optimal 3); fixed cost is 4 in that example.
- T3: equivalent source-world copies can be quotiented by identical
  target and all admitted replies; raw pair-count greedy can depend on
  duplicate multiplicity even when exact cost does not.
- Uniform minimax refusal charge degenerates to immediate refusal or
  full guaranteed recognition, not selective acquisition.
- T4: an exact inclusion-maximal hard-budget coverage frontier for a
  sound selective observer, respecting overlapping feasible replies.
  A world must be resolved in EVERY compatible continuation, not just
  one favorable branch. Correlated error requires a different joint
  response model; source misspecification can defeat refusal.

## Exact controls

[Runner](verify.py) and [frozen result](result.json) use integer/Fraction
arithmetic. All 221,184 weighted binary configurations: two 110,592-case
families, 45,360 and 65,016 recoverable cases respectively. Exact adaptive
cost no higher than greedy/fixed; same feasibility as fixed. Maximum
additive regret of fixed bank 3, target-pair greedy 3, world-count greedy
4 in this finite sweep. Target-aware greedy sometimes wins and sometimes
loses against world-count greedy. Also 5,832 overlapping interval/budget
checks against unpruned policy-success sets; 5,832 independent protected
subset checks and 5,832 uniform-refusal checks. Additional explicit
weighted, multiplicity, correlated-error and Boolean certificate witnesses.
See frozen output for per-family counts and fixture digest.

## Separate trained sensor experiment

[Protocol, results and replay](learned/README.md). Three independently
trained small synthetic MLPs, 4,096 training and 1,024 test points per seed,
32 held prototypes per seed. On finite quantized learned codebooks,
adversarial error radius 0.25, minimax cost 4 versus exact fixed 6,
greedy also 4; held modeled and ideal-center trials 96/96 correct each.
Conservative full-policy gate safely refuses all 96 trials at budget 3
and all 96 trials at noise radius 1. Misspecified calibration: 48/96
wrong and 0/96 refusals. Exact finite table guarantee does not certify
continuous neural approximation, real sensors, language models or OOD.

## Replay

From repository root, Python 3.12:

```sh
python3.12 -IB research/recognition_dynamics/rd06/verify.py --check
python3.12 -IB research/recognition_dynamics/rd06/learned/run.py --check
```

Learned replay additionally requires NumPy and the environment declared
in the frozen protocol. Numerical training and exact discrete replay are
separate evidence. The written proofs support their stated finite model;
finite examples are not proof of a universal mathematical/physical law.
No proprietary GPT/Claude activations or weights were accessed, no
production deployment, no general neural guarantee. Costs, labels,
world set and admissible replies are explicitly supplied; these are
new assumptions relative to a bare spectral reading. Decision-tree and
active-learning lineage is acknowledged in the theorem. Earlier packets
remain frozen.
