# RD-07 — Mathematics of generative recognition

20 December 2026 · research draft · [RD-06](../rd06/README.md) frozen
at `5071dc0bd77be3ec94428903acb0a4f871fc7369`.

**Can a new relation emerge from blindness, or does the observer merely
recode its old information?** Read [the written theorems](THEOREM.md).
The target, source, allowable intervention, history and access protocol
are declared, not inferred from a spectrum.

| Result | Exact statement / consequence |
| --- | --- |
| RB1: recoding obstruction | If the complete admitted packet is identical for two conflicting targets, no internal decoder alone guarantees the distinction. |
| RB2: transport birth | For universal old blind space K=ker R, intervention T can expose a pair iff RT restricted to K is nonzero; its rank is newly exposed dimension in the retained resettable bank. |
| RB2b: target alignment | Exact target gain = dim(row Gamma intersect row D), where D=L restricted to K. Single zero-gain cuts can jointly recognize a target; gain is not submodular. |
| RB3: intervention depth | K_(j+1)=K_j intersect intersection_B B^-1(T^-1(K_j)), B spans the old action algebra. At most dim K strict steps, sharp. |
| EMK chart | Hyperbolic and nilpotent seam transport with nonzero off-diagonal term exposes the sign; circular transport aliases at integer half-turns. Cayley half-gap and noise boundary are exact rational controls, distinct from the exponential. |
| RB4: destructive cut | Counterfactual word banks can recognize a target that no single irreversible adaptive trajectory can recognize. Dynamic belief state, not mere candidate count, governs next-cut access. |

## Exact finite checks (Python 3.12 standard library)

[Linear/EMK certificate](result.json) and [runner](verify.py):

- 4,096 three-dimensional linear intervention/target cases: 1,536 have
  positive total birth but zero target gain with initially unresolved
  target. This is a grid count, not an empirical probability.
- 64 two-cut target configurations, six with strict joint synergy;
  192 coordinate-invariance comparisons.
- 1,024 2x2 old/new action/readout models, 3,072 independently formed
  word-bank comparisons and 12,288 target containment checks; sharp
  depth examples for 1 through 8 new interventions, and exact
  nilpotent pulse witnesses.
- 288 nonsingular rational Cayley sector controls (108 circular,
  102 hyperbolic, 78 nilpotent), six singular parameter points
  excluded, 3,456 exact scalar interval checks including equality.

[Independent finite relational controller](agent_controls.py) and
[frozen result](agent_result.json):

- 5,832 total-action/readout tables on three states, 46,656 binary-target
  cases; 17,496 pair-depth and 8,856 partition-depth checks.
  12,096 initially target-blind cases are solvable by word banks.
- 379,600 summed reachable-belief counts across the cases (not independent
  experiments); 2,808 tables factor through initial readout forever.
- 32 passive-expression controls; XOR exposure, two-step nonshrinking
  transport, and four-world destructive two-bit reset/copy counterexample.
  No strict active/word-bank gap found within the exhaustive three-state
  binary subfamily; the separate four-world witness does exhibit that gap.

```sh
python3.12 -IB research/recognition_dynamics/rd07/verify.py --check
python3.12 -IB research/recognition_dynamics/rd07/agent_controls.py --check
```

Both replayed read-only under Python 3.12.16. Proofs address the declared
mathematical models; finite controls do not prove analytic statements.
No GPT/Claude internals, physical hardware, full Lambda compass, general
theory of discovery, or new universal law has been established. Existing
observability, information theory and automata-testing lineage credited,
as are the earlier Spectral I/II and Recognition results.

[Mathematics and physics reader map](../../../RESEARCH_READER_MAP.md)
links the earlier papers, theorems, results and their claim boundaries.
