# RD-04 independent learned relational control — locked before runs
20 December 2026. This is a deliberately separate synthetic learning task, not
the RD-03 nonlinear polynomial and not a GPT/Claude experiment.

## Model / target
Eight-dimensional residual MLP, five blocks,
h_(l+1) = h_l + 1.5 tanh(h_l W_l + b_l); h_0=x.
One fixed scalar observer readout S_l=(h_l)_0 at every depth, no output-head
training. Only terminal logistic loss updates W,b. All blocks can act from
the first update; no mandated delayed relation mechanism, no supplied
polynomial, no parity feature. Target y=sign(x_0 x_1); magnitudes independently
uniform in [0.35,1], independent signs, six nuisance coordinates uniform
[-1,1]. The exact product-of-input-signs is already available as a nonlinear
function at depth zero: empirical readout/probe failure cannot imply
intrinsic information absence, and the target is not linguistic meaning.

Fit five independent model/dataset seeds [141,142,143,144,145]. Each uses
2048 balanced training pairs (4096 rows) and an independent online shuffle
stream. A pair shares x_0, |x_1| and nuisances, with positive member having
matching sign(x_1)=sign(x_0) and negative member opposite. Initialization
weights iid normal sd=0.22, biases zero; train 1600 Adam updates, batch 128,
lr=.008, beta1=.9, beta2=.999, epsilon=1e-8, no validation/model selection,
no stopping threshold. All five models retained even if training fails.
For each model, independent 1024 probe-training pairs and 1024 evaluation
pairs (seed offsets specified in run.py). No evaluation labels participate
in model or probe fitting. Task, magnitudes, seeds and interventions fixed;
there is no out-of-distribution generalization claim.

## Fixed analyses
At every depth (input and five block outputs), evaluate:
- direct fixed scalar observer: classify score >=0 as positive; pair-order
  accuracy = fraction positive scores larger than matched negative, ties
  receiving 0.5; strict/tie counts also retained.
- identical standardized ridge-regression probes (lambda=.01 on mean squared
  loss, intercept unpenalized) trained separately on observer scalar, full
  activation, eigenvalue features (real and imaginary parts of sorted
  eigenvalues of full cumulative state-input Jacobian), singular values of
  that Jacobian, and full oriented Jacobian entries. Feature means/std fitted
  only on probe-training set; unit scale for std<1e-10.
  These are finite *numerical* spectral summaries, not RD-03 exact jet spectra;
  they use different feature counts and a common probe class, not equal
  information or proof of spectral sufficiency.
- matched-pair mean absolute score separation, pair accuracy and balanced
  zero-threshold accuracy retained even when comparison is negative.

At intermediate depths l=1,2,3,4, patch a negative member's coordinate zero
to its matched positive member's coordinate zero, propagate the remaining
unchanged blocks, record terminal score increase and fraction positive
predictions. Control patches add the very same signed displacement in
coordinate (l+1) mod 8 (nonobserver, identical Euclidean input norm).
Both perturbations are interventions at trained activations, not on-manifold
causal guarantees; control direction is fixed, not claimed to span all
alternative directions. A second lesion sets the observer coordinate of
both paired members to their common midpoint at that depth. Propagate
remaining blocks and record score-gap and pair accuracy after lesion.
Terminal head is fixed, so no last-layer tautological patch. No tuning of
intervention depth or alternative coordinate after evaluation.

Primary descriptive endpoint is the six-depth trajectory of fixed observer
vs full activation probe pair accuracy, with spectral and oriented probes
as controls. Report individual seeds and their means; no p-values,
universal layer threshold, new law, or inference about proprietary models.
If early full activations or spectral probes already separate the relation,
report it. If the fixed observer separates early or nonmonotonically, or
patch comparison is negative, report that too. The experiment tests
observer-specific availability under one standard supervised residual
architecture and task; it does not estimate RD-03's suppression exponent.

## Execution
Python 3.12 only; NumPy CPU with one BLAS/OMP thread. Source and protocol hashes
bound in output. No external weights or datasets. Run command from repository
root: `python3.12 -IB research/recognition_dynamics/rd04/independent/run.py`
and use `--check` for same-environment numerical replay with 1e-9 relative
and absolute tolerance (all nonnumeric provenance exact except Python/NumPy
versions, which must match).
