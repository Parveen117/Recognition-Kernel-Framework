# RD-01 — Recognition dynamics: anchored relational closure

**Research status, 20 December 2026:** exact bounded adapter and sharp graph bound (written proof, exact finite certificate); negative first attention-model pilot; no independent review, no GPT/Claude internal-mechanism claim, no new universal law of intelligence.

## Research direction

Turn recognition inward: investigate the emergence of reusable semantic/operational relations, not just the verification of a generated answer. The first question is whether a recognition-defect diagnostic predicts generalization before conventional diagnostics do. A second, logically separate question is what relational closure can certify even if the learning experiment fails.

Source context, pinned to the parent revision `0c25b944ea3cc6073b7340d850aabd0f8b816c98`:

- [MR-04: future-complete recognition](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorum/morphic_recognition/04_future_complete_linear_recognition.md) — exact linear memory and finite distinguishing continuations, not directly a nonlinear neural theorem.
- [Recognition Completion](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/applications/external_benchmarks/RECOGNITION_COMPLETION.md) and [Model Adequacy](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/applications/external_benchmarks/MODEL_ADEQUACY.md) — target separation and model-relative evidence.
- Nanda et al., [Progress measures for grokking via mechanistic interpretability](https://arxiv.org/abs/2301.05217), study a different modular-addition transformer, finding Fourier/rotation-based mechanisms and progress measures.
- Schaeffer et al., [Are Emergent Abilities of Large Language Models a Mirage?](https://arxiv.org/abs/2304.15004), establish the need to check metric-dependent apparent transitions.

The present adapter is distinct from their experiments; it is not a replication or priority claim.

## 1. Declared operator carrier and zero specialization

For this finite application let the ordered source be x=(a,b) in Z_p², p>=2. The admitted typed generators A_r and B_r shift the first and second operands, respectively, by r in Z_p. A carrier element is (source, ordered word, endpoint), with consistency of the endpoint required by the word. Appending an action is the lifted operator; composition is chronological concatenation. The complementary operand channel and the source survive every step. A_r and B_s commute on the endpoint but their two ordered histories are distinct.

The application zero-specialization pi_0 forgets the word and source, retaining the ordered endpoint. Then pi_0(Lift_g(s)) = g(pi_0(s)) by the definition of lifted action, and iteration proves this for every finite word. The model readout further applies the symmetric unordered-pair chart, so swapped examples must stay in the same split. Individual operand shifts are defined before this chart: they must not be assumed to act as a uniquely identified A/B operation on an unordered pair. The experimental edge catalogue projects duplicates to identical endpoint-shift constraints; the exact operator certificate keeps typed source histories separately.

The target is addition y(a,b)=(a+b) mod p. The recognized output is a probability distribution P over Z_p; the induced readout action on probabilities is the cyclic permutation S_r. Total variation (TV) is an admitted metric on this probability chart, not a primitive native metric. Equality of distributions is a zero reading of this diagnostic, not identity of internal neural states. Training step is an explicit optimizer-update count, not physical time or lambda depth.

This bounded word-carrier construction provides its own exact specialization but does **not** construct the full native lambda/compass carrier, general EMK tensor or pairing, a native nonlinear calculus, or a microscopic identification of neural coordinates. These remain open. A coordinate chart or output metric does not silently stand in for them.

## 2. An exact obstruction and a sharp completion bound

For a finite graph G=(V,E), let t_v in Z_p be an independently declared correct target at each vertex, and let each edge u->v carry the **correct** shift r=t_v-t_u mod p. Assume the observed output distribution P_v is a probability vector. Suppose each edge is assigned an upper closure-defect budget

`TV(P_v, S_r P_u) <= c_uv`

and some vertices A have independently justified anchor error budgets

`TV(P_a, delta_(t_a)) <= e_a`.

All budgets lie in [0,1]. Because shifts are permutations, the edge constraint is symmetric when its shift is inverted; use the corresponding undirected weighted graph. The de-rotated distribution Q_v=S_(-t_v) P_v puts every target at coordinate zero. The edge condition is then exactly TV(Q_u,Q_v)<=c_uv.

**Exact closure classification.** If all edge budgets vanish, Q is constant on each connected component, and any per-component constant distribution satisfies closure. In particular, P_v=delta_(t_v+1) gives zero defect and, for any nonzero shift, perfect separation between the two output labels, yet zero correctness at every vertex. A zero-error anchor in each connected component suffices for completely correct outputs; an unanchored component can retain an arbitrary wrong offset. Closure plus separation does not entail truth.

**RD-01 anchored radius (sharp in the declared uncertainty model).** Let dist_c be shortest-path length using edge budgets. Define

`B(v) = min(1, min_(a in A) [e_a + dist_c(a,v)])`

with the inner minimum infinite if no anchor is reachable. Then *every* compatible family of output distributions satisfies

`TV(P_v, delta_(t_v)) <= B(v).`

If B(v)<1/2, the correct target is necessarily the unique largest-probability label.

Proof: rotation preserves TV. Along any path from an anchor a to v, the triangle inequality bounds TV(Q_v,delta_0) by the anchor error plus the sum of edge budgets. Take the minimum, and use TV<=1. For sharpness, shortest-path distance to an auxiliary root joined to each anchor with edge weight e_a, clipped at 1, is B. The distance function gives |B(u)-B(v)|<=c_uv, and B(a)<=e_a. Choose Q_v=(1-B(v))delta_0+B(v)delta_1 at every v (p>=2). These are lawful distributions, satisfy each edge/anchor budget and attain TV(Q_v,delta_0)=B(v) simultaneously. Rotate back. At B=1/2 the construction ties the correct and wrong label; at B>1/2 the wrong label wins. Thus no smaller universal pointwise bound or larger strict guarantee follows from just these declared constraints. QED.

The construction is a finite TV/shortest-path argument; ingredients are established mathematics. No new graph-theoretic priority is asserted. The contribution is a recognition-completion adapter with a sharp extremal witness, interpretable anchor condition and explicit hallucination/correctness counterexample. It is not about an unobserved test vertex unless its edge constraints and anchors are actually established. If an edge shift itself is wrong, the theorem is inapplicable. Correct synthetic labels do not establish anchor validity for a natural-language claim.

## 3. Fixed learning pilot — actual negative result

`rd01.py` uses a small, single-query attention network implemented in NumPy, with trained operand embeddings, query/key/value, residual ReLU feedforward and a categorical softmax head. It is **not** a full large language model. Permutation invariance is built in; do not count commutativity as learned. P=23, width 24, 276 unordered input pairs, 124 training / 69 diagnostic / 83 test per split. Eight independently seeded splits and initializations; both decoupled decay settings (0.1 and 1.0) share a seed's split and initialization. AdamW-style full-batch updates, learning rate 0.01, 2,400 updates per run, fixed measurements every 40. Sixteen runs, no external data.

Diagnostic edges are fixed shifts r in {1,2,5} of either operand with **both endpoints in the diagnostic split**. Across the eight seeds there are 84–108 distinct endpoint-shift edges. No held-out test example is included in this catalogue. C is mean TV(P_v,S_r P_u), and S is mean TV(P_v,P_u); these are separate diagnostics, not an unstable ratio. They measure behavior, not causal internal representations. The split graph has 4–7 connected components, illustrating the need for anchors; test vertices are outside this graph.

Five controls: uniform, true addition, fixed wrong offset, constant concentrated output and train-only memorizer. A uniformly predicting model and train-only memorizer both have (C,S)=(0,0) on the diagnostic graph. True addition and global wrong offset both have (C,S)=(0,1), but accuracies 1 and 0, respectively. The constant delta has (C,S)=(1,0). Thirty sampled gradient coordinates were compared with finite differences; maximum absolute discrepancy 3.2e-11.

### Prediction audit

Predict unseen accuracy 200 optimizer updates ahead from available diagnostics. Leave one seed group out, including both its regimes; fit linear ridge on all other groups, standardize only on fit-group data, clip predictions to [0,1]. Conventional features: log update count, decay, current train loss/accuracy, diagnostic cross-entropy/accuracy/entropy. Enhanced model adds C and S only. Persistence baseline uses current diagnostic accuracy. Fixed research support gate: pooled MAE strictly improves AND enhanced wins >=6 of eight seed groups. This gate was defined in the experiment code before the full run (not an independent preregistration); all checkpoints are retained, no selection. Overlapping checkpoints are not independent experimental units: 8 seed groups, 880 correlated predictions. This is retrospective group cross-validation, not a prospective validation on new tasks.

| Measure | Observed |
| --- | ---: |
| Final train accuracy | 16/16 runs at 100% |
| Mean final test accuracy | 1.4307% |
| Largest test accuracy at any recorded checkpoint | 8.4337% |
| Nominal uniform random-choice accuracy | 4.3478% |
| Final closure defect, range | 0.8119–0.9659 |
| Final separation, range | 0.8149–0.9316 |
| Persistence MAE | 0.0102388 |
| Conventional ridge MAE | 0.0089439 |
| Enhanced ridge MAE | 0.0086728 |
| Enhanced seed-group wins | 4/8 |
| Predefined support gate | **NOT MET** |

The model memorized. No meaningful grokking transition occurred; therefore the intended emergence-prediction hypothesis remains unresolved, and the data do not establish that the diagnostic predicts grokking. The modest pooled MAE difference is not persuasive. The chosen attention architecture/training regime is a failure case, not evidence that transformers generally cannot generalize.

## 4. Replay and status

Python 3.12.16, NumPy 2.3.5, single BLAS threads in the observed run. From this directory:

```sh
python3.12 -B rd01_anchor.py --verify rd01_anchor_result.json
python3.12 -B rd01.py --verify rd01_result.json
```

The exact standard-library anchor certificate checks 2,500 ordered two-action words, 104 rational graph cases (Dijkstra vs independently coded Floyd-Warshall bounds plus an extremizing witness), history collision, false tightened bound rejection, wrong-offset condition. Proof and exact finite controls are separate. No third-party formal proof checker.

The empirical verifier retrains all 16 runs, checks the source SHA-256, fixed input/diagnostic split digests, all saved trajectories, five behavioral controls, sampled gradient check and prediction comparison. Numeric tolerance 1e-7 for BLAS variation; replay passed on the same declared environment. The payload hashes bind the contents but are not source authenticity without the pinned source. Retain the failed outcome.

Exact result digest: `a710f8a81f3c8a3d6521ae1aecff6b789334f344833ebe4dc2d2530accae0474`.
Empirical result digest: `60cd22ba0275d8808b1eb53abc7ca43fefaa863a94221c2b3e9afdef8fc1e631`.

The parent framework application replay also passed (synthetic 30 examples, 30 reversals, 30 missing inputs rejected; 90 transitions; digest `76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5`). That result is separate from RD-01 and does not establish field accuracy.

## 5. Next gate: RD-02

1. Directly replicate a published modular-addition grokking architecture/configuration that produces generalization, with frozen training and evaluation partitions, no changing RD-01.
2. In a separate prospective protocol, test whether closure and separation improve predictions of the transition over ordinary loss, entropy, accuracy, Fourier progress measures and architecture-specific baselines. Use held-out seeds/tasks and include runs that never grok.
3. Add latent intervention/ablation and coordinate-invariant diagnostics to separate behavior from internal causal mechanisms.
4. Develop the explicit full native operator-carrier lift; test whether a mathematical restriction on admissible learned relations follows that is not already an established equivalence/observability result.
5. Only then transfer the question to open-weight language models and, separately, behavioral GPT/Claude studies. Do not infer private internal mechanisms from outputs alone.

No production deployment, new universal theorem of intelligence, general hallucination elimination or external validation is claimed.
