# RD-08 — Constructive relation synthesis

20 December 2026 · research draft · [RD-07](../rd07/README.md) frozen
at `fa581e8dfb9c93d49f5b96466209436fa448e6ca`.

**Can we derive the effective cut from existing primitive relations,
rather than supplying that cut externally?** Read the [written derivations](THEOREM.md).
The full carrier and signed primitive actuators are declared, not inferred
from old observable packets. The construction extends restricted-protocol
access, not universal old-word recognition by mere recoding.

| Result | What is established on the admitted model |
| --- | --- |
| GC1 | Two three-channel shears produce an exact pure target cut by a four-pulse closed commutator. No direct target shear supplied. |
| GC2 | Closed amplitude effort 4 sqrt(pq m); with intermediate return waived, 2 sqrt(2pq m). Sharp two-reading noise error 2 eta/abs(Omega). |
| GC2b | Vector target is realizable iff it lies in the bilinear span. Projective-norm effort lower bound is not always attained; trace target costs 8 rather than coarse bound 4 sqrt(2) at unit weights. |
| GC3 | Minimum closed vector pulse count 2r+2 for nonzero target, with r minimum matrix rank of a preimage under the admitted bilinear map. Arbitrary signed vector pulses essential; trace witness attains 6 pulses and effort 8. |
| GC4 | In directed shear graphs, pair distinction depth is shortest directed path; balanced commutator construction gives pure target shear of cost at most 2d² primitive pulses (not an optimum isolation claim). |
| GC5 | In the EMK seam chart, the algebra spans all 2x2 matrices but the J,R word group has order 8; a nonzero shear is algebraic, not executable as their word. |
| GC6 | Unknown source gain and target rescaling preserve all word transcripts. Independent calibration with a known target yields an explicit ratio error bound. |
| GC7 | Admitting pairing-adjoint return cuts gives exact birth rank equal to forward write rank into old blind space. Inverse alone cannot; normal generators cannot. Pairing/source ambiguity matters. |

## Exact certificates (Python 3.12 standard library)

- [Scalar/vector and calibration runner](verify.py), [frozen result](result.json):
  87,381 unit and 37,449 mixed-amplitude words (124,830 total);
  214,704 weighted inequality checks; 108 exact optimum witnesses,
  5,184 two-read noise corner checks; 81 tensor targets
  (1 zero, 32 rank1, 48 rank2), 37,449 short vector words; 324 gauge
  prefix checks, 324 ratio error checks, 108 zero-lower-gain refusals.
- [Graph and EMK runner](graph_controls.py), [frozen result](graph_result.json):
  4,096 directed four-vertex graphs, 49,152 ordered distinct source-observer
  pairs (24,576 depth1, 10,752 depth2, 1,536 depth3, 12,288 unreachable),
  60 simple paths, 180 signed rational coefficients, 960 cut-grade
  checks, balanced path lengths up to 16 (256 pulses at d=16);
  7 nonzero algebraic-but-not-word shears rejected.
- [Adjoint return and pairing runner](adjoint_controls.py),
  [frozen result](adjoint_result.json): 3,072 exact models across three
  positive-definite pairings, 6,144 birth-rank equalities,
  2,304 inverse-preservation checks, 384 all-normal controls,
  3,072 independent metric-dual filtration comparisons,
  sharp adjoint depths 1–8; 51/1,024 otherwise identical old models
  have a different completed rank under the different pairings.

```sh
python3.12 -IB research/recognition_dynamics/rd08/verify.py --check
python3.12 -IB research/recognition_dynamics/rd08/graph_controls.py --check
python3.12 -IB research/recognition_dynamics/rd08/adjoint_controls.py --check
```

Counts are finite deterministic checks, not empirical probabilities or
independent physical experiments. Written proofs are separate from
finite replay. No model training or GPT/Claude internals were accessed.
Heisenberg and elementary commutator, rank factorization, graph
reachability and reducing-subspace methods have established lineage;
no universal first-discovery or physical-law claim. Physical actuator
availability, signed inverse control, calibration, and pairing selection
must be established separately. A guessed pairing/gain can produce
apparently coherent but false recognition. No full Lambda compass or
production deployment established.

[Mathematics and physics reader map](../../../RESEARCH_READER_MAP.md).
