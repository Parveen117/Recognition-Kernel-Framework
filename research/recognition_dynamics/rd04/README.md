# RD-04 — Learned recognition depth, analytic rigidity and fragile spectral recovery

20 December 2026. [RD-03 source](../rd03/README.md) at
`3c4b47989c36e950a13237385b010a2314836419` is frozen.
The existing Spectral Blindness I/II and NSB1 results are not claimed
as new. This stage has a written scoped theorem, exact finite rational
controls, two distinct finite trained neural experiments, and explicit
failure cases. No proof assistant, external independent review,
pretrained language-model experiment, GPT/Claude internals, universal
recognition law, physical identification or production claim.

## 1. What changed mathematically?

[Analytic theorem and perturbation obstruction](THEOREM.md), building
on the RD-03 native conjugate reflection J=iota conjugation, J²=I,
the real-expansion factors rho,1/rho and its fixed/complement channels.
For an admitted analytic cross-transfer
`T(u,v)=(rho*u+f(v),v/rho+g(u))`, f even with leading order q and
g with leading order m, q even >=2 and m>=2, the axis sign pair agrees
for seam depths 0,1,2 and has nonzero third-depth leading difference

    2q b a^(m+1) rho^(-2(q-1)) v^[q(m+1)-1].

This is an analytic local extension of the polynomial axis result,
not RD-03's global inverse for all states. Add a tiny odd term e*v^p
to f: first-cut sign difference is exactly 2e*v^p, while every finite
origin-jet characteristic polynomial is unchanged (triangular origin
linearization). When p>=3 even the complete linearization is unchanged.
When p<N, the new first-cut term dominates the clean third-cut term
below a sufficiently small magnitude. The leading-order crossover is
derived in THEOREM.md. This is a scoped structural-instability result,
not a general instability theorem for every neural network. The source
state, complementary channel and ordered history are retained; word
depth is not time or differential order.

On axis points, origin and local Jacobian characteristic polynomials
are blind here; for the even family the local squared-singular pair
spectra are also exactly identical on that axis. Not so for all off-axis
points or arbitrary trained models. Exact Python 3.12 checks
([result](exact_result.json)): 108 higher-polynomial analytic fixtures,
648 odd-leak controls, 216 axis singular controls; replay PASS. These
finite checks do not prove the general analytic theorem; the written
proof uses Taylor expansion and the mean value theorem.

## 2. Learned transfers (controlled positive/negative comparisons)

[Locked protocol](PROTOCOL.md), [learner](learn.py),
[all seeds, weights and metrics](learn_result.json).
Eight held evaluation seeds, three matched 96-parameter learned
operator configurations per seed, 24 fitted f networks and eight
shared g networks (the g training objective/initialization are identical
within seed, so train it once). All 24 complete operator configurations
are retained. Parity projection deliberately imposes symmetry and
requires additional forward evaluations, so this is not an equal
FLOP comparison or evidence of spontaneous native geometry. All models
fit the same one-step synthetic pair transfer and have identical origin
characteristic polynomial; TANGENT and EVEN have identical full
origin Jacobian.

| Variant | Sign first distinguishable (axis, noiseless model) | Fitted slope mean | Mean held test one-step RMSE | Mean held test 3-step RMSE |
|---|---|---:|---:|---:|
| FREE (anchored, odd linear term allowed) | 1 | 0.99303 (first) | 0.000802 | 0.192465 |
| TANGENT (same tangent, odd cubic allowed) | 1 | 2.98301 (first) | 0.000370 | 0.175909 |
| EVEN (even f/g, same tangent) | 3 | 5.00014 (third) | 0.000344 | 0.175597 |

All three families met predeclared 8/8 primary/count gates (FREE and
TANGENT threshold >=6/8). All 24 step RMSE passed <=0.025. For every
EVEN run first two numerical seam gaps <=1e-14, third fitted slope
4.99996..5.00028, and the smallest-scale gap/asymptote ratio within
0.9999985..1.000039. Removing g exactly deletes the sign transfer
(8/8 numerical controls), while removing f's symmetry from the very
same stored weights reveals first-order leakage (first slopes
0.99310..1.00131). Intervention one-step RMSE worsens to 0.13120 and
0.11934 respectively: earlier sign availability does NOT show a better
learned physical/mathematical operator. An origin local spectrum alone
distinguished none of the examined signed axis states in any of the
24 learned configurations; initial squared-singular summaries
distinguished the paired states above the descriptive tolerance in
8/8 FREE and 8/8 TANGENT, 0/8 EVEN runs. Local observations outside
the axis can differ; no blanket spectral insufficiency.

At known candidate magnitude, componentwise bounded seam error
epsilon=1e-8: average count of separable scales out of 7 at depths
0,1,2,3 was FREE [0,7,7,7], TANGENT [0,4.625,5.25,5.375],
EVEN [0,0,0,4]. At epsilon=1e-5: FREE [0,6.125,6.625,6.875],
TANGENT [0,1.75,1.875,2.125], EVEN [0,0,0,2].
All full-state oracle sign pairs are separable at input for either
epsilon; the linear-only seam baseline never separates them. These
are known two-candidate error-box thresholds, not a noisy arbitrary
state decoder or measured neural hardware noise.

**Negative extrapolation result.** All three one-step RMSEs are small,
but their full initial-domain 3-step mean RMSEs are much larger. A
separate, explicitly post-outcome [support-domain audit](posthoc.py)
([result](posthoc_result.json)) found that an average 194.5/512 test
reference trajectories (38.0%) leave the training input cube before
completion; 317.5/512 stay in it. Reference-in-range 3-step RMSE
FREE 0.002219, TANGENT 0.000927, EVEN 0.000839. Reference-out-of-range
FREE 0.311275, TANGENT 0.284448, EVEN 0.283927. This stratification
does not replace the full evaluation or fix extrapolation. Learned
symmetry protects a specified local sign exponent, not global accuracy.

One serialization-only fix after the first training evaluation:
NumPy scalar bool/int types needed conversion to Python scalar in
JSON output. No data, experiment, gate, metric or numerical computation
changed. The pre-evaluation source hash was
`a68e9d1d3c1a9f3c29f5fd7a7598a95fc6ca2c6daddbbf488d8862aeb1bc6af9`;
the final verifier hash is stored in learn_result.json. The first
run completed all eight seeds but failed serialization. The corrected
run and same-environment full replay completed. Protocol unchanged.

## 3. Independent task: ordinary learned residual network

[Separate frozen protocol](independent/PROTOCOL.md),
[code](independent/run.py), [numerical result](independent/result.json).
Five independent ordinary residual MLPs (8 coordinates, 5 blocks) with
no RD-03 polynomial or stipulated parity projection. Task sign(x0*x1)
on held balanced matched pairs with six nuisances. All trained to 100%
training accuracy, 99.99% mean held terminal classification accuracy.
No pretrained data, linguistic meaning or out-of-distribution claim.
Nonlinear target function is already available at input; the probes
do not certify intrinsic information absence.

Mean paired-order accuracy (%):

| Depth | Fixed u observer | Full activation ridge | Cumulative Jacobian eigenvalue ridge | Singular ridge | Oriented Jacobian ridge |
|---:|---:|---:|---:|---:|---:|
| 0 | 50.00 | 49.96 | 50.00 | 50.00 | 50.00 |
| 1 | 49.45 | 99.20 | 95.18 | 90.16 | 93.83 |
| 2 | 79.71 | 100.00 | 92.44 | 86.45 | 99.84 |
| 3 | 100.00 | 100.00 | 91.89 | 84.73 | 99.94 |
| 4 | 100.00 | 100.00 | 90.06 | 86.25 | 99.96 |
| 5 | 100.00 | 100.00 | 89.88 | 83.38 | 99.96 |

All probes use ridge class with separately fitted standardized
features; feature counts differ. This is a strong *negative control*
for a general spectral blindness claim: early fitted activation and
spectral probes recover the relation while the fixed observer does
not. This is observer-relative delay, not intrinsic absence or an
estimate of the RD-03 exponent. It also shows that a high final score
does not identify the learning mechanism.

At intermediate layer 4, replacing the negative member's observer
coordinate by the paired positive coordinate yielded 99.92% positive
terminal outputs vs 0% for the specified equal-norm perturbation
of a nonobserver coordinate. Midpoint lesion of that observer channel
in both members retained 80.29% pair ranking; other coordinates can
carry distinctions. Earlier lesions did not erase the target. Such
patches can go off manifold; no global necessity/sufficiency claim
about a single pathway. Finite-difference cumulative Jacobian checks
max absolute discrepancy <1.2e-9. Same-environment replay passed.

Probe/control lineage: [Hewitt and Liang, Designing and Interpreting
Probes with Control Tasks (2019)](https://aclanthology.org/D19-1275/),
[Nanda et al., Progress measures for grokking via mechanistic
interpretability (2023)](https://arxiv.org/abs/2301.05217). These
papers are context, not replicated experiments. The contribution
is the specific recognition-kernel perturbation theorem and its
limited trained-model/delayed-observer comparison.

## 4. Research gate, reproducibility and future development

All checks use Python 3.12. RD-01 through RD-03 and their frozen
certificates were not regenerated.

    python3.12 -IB research/recognition_dynamics/rd04/exact.py --check
    python3.12 -IB research/recognition_dynamics/rd04/learn.py --check
    python3.12 -IB research/recognition_dynamics/rd04/independent/run.py --check
    python3.12 -IB research/recognition_dynamics/rd04/posthoc.py

The last command prints a deterministic JSON audit; its output was
compared byte-for-byte to posthoc_result.json. The learned numerical
replays are separate from the exact certificates. NumPy recordings
are environment-specific; no bit-identical guarantee across platforms.

The root synthetic application replay separately passed: 15
challenges, 30 examples, 30 reversals, 30 missing inputs rejected,
90 transitions; digest
`76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5`.
No field validation. Full canonical navigation suite unavailable
without complete repo checkout; changed links checked separately.

Next focus: observer selection relative to a recognition target,
quantified stability of a selected blindness fibre under admissible
perturbations, train-time vs inference-time distinctions, and a
prospective intervention on an accessible pretrained transformer.
No current proprietary GPT/Claude access or real transformer-language
mechanism is demonstrated; this session's environment has NumPy,
not PyTorch or transformer model weights.
