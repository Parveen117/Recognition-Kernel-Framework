# RD-02 evaluation protocol

Locked in this file and the model/evaluation source before running evaluation
seeds 101–108. An exploratory calibration seed 100 was run first; only train and
diagnostic metrics were evaluated, never test labels. The selection is an
internal prospective split, not an externally timestamped preregistration.

Source-inspired architecture: Google PAIR's factored shared-embedding ReLU MLP
(https://pair.withgoogle.com/explorables/grokking/), reduced to p=31, embedding 24,
48 hidden units. This is an adaptation, not a reproduction of their exact setup,
and is not a transformer. No built-in Fourier features: learned embedding, input
projection, output projection, tied output embedding. Unordered pairs are kept
together by symmetry. For every seed 223 training, 124 diagnostic, 149 test of
496 total. Decoupled weight decay; full batch AdamW-style updates at lr=.006.
A fixed exploratory seed compared ReLU and square activation, three decays
(.1,.5,1). ReLU .5 had a delayed diagnostic transition, .1 did not; these two
regimes are selected. Keep all six pilot trajectories. No tuning after the
evaluation outcomes. Eight independent new seeds 101–108, both settings for
each, 12000 updates, checks every 200. Retain all runs and checkpoints.

Delayed generalization (operational): a checkpoint with training accuracy >=.95
and test accuracy <=.50, followed at least 400 updates later by first test
accuracy >=.90, and final test accuracy >=.90. This is an accuracy-based criterion;
continuous cross-entropies are retained. A transient high score is not enough.
No universal phase transition follows.

Primary question: does adding relational diagnostics predict untouched test
accuracy 600 updates ahead on new seeds better than current conventional
diagnostics? Leave the entire seed group out, including both regimes; fit ridge
(lambda=1), train-only scaling, clip predictions to [0,1]. Conventional includes
step, decay, train and diagnostic losses/accuracy, diagnostic entropy, diagnostic
confidence, weight norm, effective-input and embedding Fourier top-three
frequency share and spectral entropy, diagnostic true-class mean mass.
Augmented adds edge closure TV, separation TV, de-oriented diagnostic output
dispersion, and diagnostic mean-distribution margin. Only diagnostic outputs
and declared transformations/labels, never the full-grid or test metrics, can
enter features. The baseline already has access to the diagnostic labels.
Use current diagnostic accuracy as persistence comparator.

Primary early subset: current training accuracy >=.95 AND diagnostic accuracy
<=.8; no test metric selects these rows. Secondary all eligible checkpoints
(exclude step zero and any checkpoint lacking the exact horizon). Prediction
is retrospective leave-seed-out; labels from the other independent seeds are
used to fit the forecast. Overlapping checkpoints are not independent samples.
Primary support gate: both comparisons must improve pooled MAE and win >=6/8
seed groups, and >=4 of 8 .5-decay runs must meet delayed-generalization
criterion. Otherwise no confirmation of incremental predictive power.

Descriptive only: full-grid probability tensor off-resonance energy,
generator-gap bound, orientation margin, exact population error bound from
the mathematical derivation. These use known addition shifts on all input
pairs and cannot be forecast features. Evaluate numerical projection vs FFT
identity. Fixed interventions at steps 400, 2400, 12000: remove each conjugate
harmonic from effective token-input matrix E@A, freeze effective output
matrix B@E.T, compare diagnostic/test accuracy to raw and closest-energy other
harmonic. No claim of full hidden-circuit reconstruction or matched random
ablation; report the closest-energy mismatch and all pairs.

Retain exact rational proof controls separately from numeric replay. Python
3.12 only. The finite operator-word adapter from RD-01 is the typed source
carrier and the endpoint specialization; neural coordinates and TV/L2/Fourier
are admitted charts, not a native full lambda/compass derivation.
