# RD-06 learned cut bank — frozen synthetic protocol

A miniature, synthetic learned sensing experiment, NOT a language-model
mechanism or an estimate of real sensing accuracy. Model, costs, noise,
seeds, evaluators and refusal rules fixed before model evaluation.

* Hidden input has four real coordinates: selector g, left l, right r,
  persistent calibration sign s. Magnitudes uniform [0.55,1.35], independent
  signs in {-1,+1}. Target is sign(l) for negative g and sign(r) for positive
  g. Four sensor teaching labels are sign(g), sign(s),
  sign(s)sign(l), sign(s)sign(r). These intended sensors and target are
  supplied relations; the sensor *functions* are fit from raw coordinates.
* Train a dense 4->24 tanh->4 tanh MLP with mean squared sensor-label loss,
  Adam (lr .012, betas .9/.999, epsilon 1e-8, 1400 updates, batch 128).
  4096 independently sampled training points per seed (201,202,203).
  One BLAS thread; float64. Independent 1024-point test set and held finite
  codebook of 32 points per seed (two random continuous magnitude
  prototypes per each of the 16 sign tuples). No test-driven tuning or
  removal of seeds.
* Planning responses are quantized learned predictions: nearest integer of
  20*output, so a single observation unit is 1/20. This finite table,
  including labels of the candidate worlds, is the admitted forward model,
  not a certified uniform approximation of a continuous sensor field.
  Sensor action costs fixed to (1,1,2,2). Bounded additive reading error
  eta=.25 (5 integer units), closed intervals. Allow any real reply within
  bound; exhaustively enumerate distinct posterior sets by endpoints and
  interval middles. Repeated measurements have arbitrary bounded error;
  a query having a feasible unchanged posterior cannot reduce worst-case
  recognition cost at that state. Only queries strictly shrink the target-
  mixed candidate set for every answer. Terminal commitment only if
  target label constant; empty or ambiguous/no-budget sets refuse.
* Compare exact minimum-cost minimax adaptive policy, exact minimum-cost
  fixed query bank (pair separation by disjoint closed intervals), and
  deterministic greedy policy maximizing worst target-pair-count
  reduction/cost (tie: smaller cost, action order). All costs are
  worst-case among complete recognition runs with admitted hypotheses;
  no-precision/no-policy is distinguished from a finite cost.
* Exhaustive audit: for every modeled world and every reply region
  compatible with it, the policy retains the world, never commits a
  different target, and worst cost equals the DP bound. Also simulate
  center readings for each world and compare costs and answers.
  Budget 3 gate: refuse if no complete policy within remaining guaranteed
  cost; this is deliberately conservative rather than a maximal partial
  success policy. Noise eta=1.0 control (all heads tanh-bounded, hence
  every candidate admits reply 0 to every cut).
* Source-mismatch interventions: evaluate ideal teaching-label sensor
  center readings (quantized ±20) with (a) full codebook, (b) codebook
  misspecified by retaining s=+1 worlds only. Exact counts correct,
  wrong and refusal, not an OOD guarantee. In particular, a consistent
  wrong source can evade contradiction/refusal. Labels used for these
  accounting comparisons never enter model fitting on test points.
* Replay must reproduce frozen result.json under this environment;
  numeric training metric summary quantized to 8 decimals. Exact policy
  costs and finite integer tables are discrete outputs, independent
  from declarations of continuous or hardware field accuracy.
