# RD-09 — Target-first calibration and self-learning observers

20 December 2026 · research draft · [RD-08](../rd08/README.md) frozen
at `e75014c93a502fdac59b42f70cacb94ae4c72289`.

Question: need an observer learn the entire law, or just the law
information required for its target and next action?
[Written hypotheses and proofs](THEOREM.md). Unknown law/source
families, reference access, error bounds and acquisition budgets
are explicitly declared, not inferred from spectra.

| Result | Exact statement within the admitted model |
| --- | --- |
| SL1 | Rank-constrained unknown-law state posterior is an affine inside fibre plus either all outside-anchor states or none, under the rank-extension criterion. For invertible G, y in calibrated image iff x unique. Worst-case d independent exact anchor probes, even adaptive. |
| SL2 | Arbitrary linear source, known requested input v, independent response noise: minimax scalar risk = eta ||q|| min_(H a=v) ||a||_1; outside span unbounded. Adaptive design cannot improve minimax over best fixed bank under the stated fixed-target and feasibility hypotheses. |
| SL2b/c | RD08-derived amplitude cost with unrestricted directional probes: target-specific error 16 p_A p_B eta ||q|| ||v||/E². Universal future unit direction prediction with at most d probes: 16 p_A p_B eta ||q|| d^(5/2)/E². Orthogonal equal-length calibration attains the latter. These are conditional error/cost laws, not a physical constant or general AI scaling law. |
| SL3 | Distinct noisy unknown-state calibration model: exact compatible anchor coordinates iff ||y-Bc||<=eta+delta||c||, under spectral-norm calibration error and invertibility margin. Exact-target case is an ellipsoid with sharp scalar endpoints. |
| SL4 | A safe next cut can be recognized without a unique law if all compatible acceptable-action sets share a cut. Pairwise intersections are insufficient; minimal obstruction hyperedges yield exact fixed-bank cover. |
| SL5 | Persistent finite law calibration: optimal target cost 4 vs full-law-first/fixed cost 6 (greedy target also 4). Wrong source model may certify wrong target. |

## Exact certificates and comparison

- [Linear and robust-calibration runner](verify.py), [result](result.json):
  17,964 rank-extension posterior cases (4,095 constructed exact
  extensions), 2,187 finite matrix controls; 2,050 primal-dual
  risk equalities, 6,150 indistinguishable-law lower witnesses;
  270 rational two-dimensional designs and eight orthogonal
  optimum cases; 7,056 exact-target noise-feasibility cases,
  212 rank-one source witnesses, 848 ellipsoid scalar checks,
  48 sharp extrema, 1,356 nonzero-target-noise controls.
- [Finite law and safe-action runner](finite_controls.py),
  [result](finite_result.json): 16-world source/selector/target family;
  target adaptive/greedy/fixed costs 4/4/6, joint law+target cost6;
  eta<1/2 separates, equality does not. 16/16 exact center answers
  retain 2 compatible laws at terminal nodes. Omitting one source
  family yields 8/16 wrong; reference/production gain sign
  reversal 16/16 wrong with zero refusals. Safe-action sweep:
  1,000,188 bank comparisons; pairwise-only rule falsely guarantees
  10,584 cases, exact hyperedge rule matches posterior enumeration.
- [Separate synthetic calibration experiment](learned/README.md):
  unknown gain/offset with 80 held source/target worlds and four reference
  options. At eta=1/5 one adaptive reference robustly covers 80/80 vs
  72/80 best fixed one; fixed two covers 80/80; greedy ties adaptive.
  Boundary/center 720 trials: adaptive gate 720 correct, matched
  single-reference min-norm LS 662 correct / 40 wrong /18 refuse.
  450/720 target answers retain multiple source laws. At eta=3/5
  robust counts 46/80 vs 36/80 fixed one (not boundary stress rates).
  Hidden held-only quadratic mismatch: 171 wrong admissions/720
  despite exact model-relative gate. No neural training or hardware.

```sh
python3.12 -IB research/recognition_dynamics/rd09/verify.py --check
python3.12 -IB research/recognition_dynamics/rd09/finite_controls.py --check
python3.12 -IB research/recognition_dynamics/rd09/learned/run.py --check
```

Python 3.12 standard library, exact integer/Fraction arithmetic.
All finite counts are declared deterministic controls, not independent
statistical samples or benchmarks on real devices/LLMs. The two model
families in SL1 and SL2 are distinct (invertible/rank-prior vs
unrestricted linear), as are the noise contracts in SL2 and SL3.
Prior set-membership, optimal-recovery and LP lineage acknowledged;
not a claim of novel general information theory. No inference of a
primitive physical source law from arbitrary data, full Lambda carrier
construction, external review, GPT/Claude mechanism, or deployment.
The source class and reference/production relation require independent
validation.

[Mathematics and physics reader map](../../../RESEARCH_READER_MAP.md).
