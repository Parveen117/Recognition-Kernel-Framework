# WG-03 — mathematics-guided real-data learning and support repair

**22 December 2026 · real archived-data benchmark.** WG-01 proved an
optimal-first rule for exact observations; WG-02 extended it to rectangular
set-valued readouts. WG-03 acquires new training evidence where the current
model lacks recognition support, updates the model, and freezes it before
testing. Source parent [bd17906](https://github.com/Parveen117/Recognition-Kernel-Framework/commit/bd1790684c8bebc09e935cd34e61aaa94a8f9aee);
[WG-02](ROBUST_DISCOVERY.md), [WG-01](WITNESS_GUIDED_PLANNING.md),
[Recognition Completion](RECOGNITION_COMPLETION.md) and
[MR-04](../../theorum/morphic_recognition/04_future_complete_linear_recognition.md).
The mathematical mechanisms below are finite support-set learning and greedy
maximum coverage; no novelty or priority claim over those classical methods.
The framework contribution is the executable recognition-residue acquisition
loop, its exact accounting and its separation of model coverage from truth.

## 1. Typed finite carrier and observational learning

The declared carrier is a finite labeled prototype table (center a, target
T(a)), an unlabeled development pool U, feature cut labels P, three-valued
readings from train-fitted bins, and integer Hamming tolerance r. Each prototype
represents the full response language B_r(a) of vectors differing from a in
at most r named coordinates. The full finite source table and ordered
acquisition history remain available; the present candidate set is its
projection. We introduce a bounded global mismatch budget: the language is
generally **not** rectangular, so WG-02's rectangular theorem is not applied
without modification.

For an ordered partial readout h define the remaining budget

    b_a(h) = r - number of mismatching observed coordinates.

The update for a new single-use probe decrements this budget by one exactly
when its reading differs. Retain a prototype iff b_a(h) is nonnegative.
Induction on the ordered history establishes exact equivalence to the existence
of a full admissible vector extending h (fill unseen coordinates with the
center). At r=0 this recovers exact signature filtering; empty history recovers
all registered prototypes. For two surviving prototypes a,b, with residual
budgets u,v, their remaining response languages intersect iff the number d of
their differing remaining coordinates is at most u+v. Necessity follows by
counting mismatches at those d coordinates; sufficiency allocates the d
differing coordinates between the two budgets and uses shared values elsewhere.
This is a finite Hamming-ball identity, not a physical law or construction of
the full native lambda/compass carrier.

The application uses no probabilities in its recognition-support rule. An
admitted single target is conditional on the registered model. Empty support
means the model does not explain the reading. A competing target means open
residue; both can warrant refusing rather than guessing. A previously unseen
world need not lie in the registered support: even a mathematically correct
within-model recognition can be wrong externally. No general dynamical,
physical, full-carrier or calibrated risk claim is made.

## 2. Exact training acquisition rule (WG-03)

Let M be the currently labeled prototypes, U the frozen unlabeled development
pool, and use a fixed acquisition radius r_train=1. Define the unsupported
residue

    R(M) = {u in U : no a in M has d_H(u,a) <= r_train}.

Acquire a label of i in the remaining pool maximizing

    gain(i | M) = |R(M) intersect B_{r_train}(i)|.

The selected label is supplied by the training oracle only after the
selection. No test/calibration label is acquired this way. Add (i,T(i)) to M;
this exactly removes gain(i|M) unsupported pool rows, regardless of the
label. Retain a record of the selected ID, revealed label and before/after
coverage. When R is empty, choose by the same five-neighbour uncertainty
rule as the matched comparator.

**Proof and budget bound.** For initial M0, assign each candidate i the set
S_i = R(M0) intersect B_{r_train}(i). With selected set A the added support
is the size of the union of S_i for i in A. This is monotone and its marginal
gain is nonincreasing as A increases, since only previously uncovered
elements contribute. The rule is therefore a greedy maximum-coverage
algorithm. If OPT is the best additional support obtainable with b label
requests, a maximum remaining marginal covers at least (OPT-current)/b:
the b optimal sets together cover the outstanding optimal gain. Iterating
gives support at least [1-(1-1/b)^b] OPT after b requests (b>=1).
The result concerns only coverage of the declared unlabeled pool under
r_train, not correctness of labels, predictive accuracy, or coverage at
the subsequently calibrated radius. Adding a contradictory label can
increase ambiguity even as support expands. A negative control tests this
explicitly. This is conventional submodular maximum coverage expressed
through open recognition residue, not a claim of a new approximation bound.

## 3. What mathematics asks next at inference

After calibration, preserve each compatible prototype's mismatch budget.
For each unused cut p and possible reading v, compute the compatible
population C_v. Let n_k(C) denote the number of prototypes with label k.
The opposite-target pair residue is the exact integer

    R(C) = sum over k<j of n_k(C) n_j(C).

Choose p minimizing the maximum R(C_v), then the sum over v, then the feature
index. This is a one-step worst-residue criterion, **not** an optimal
full-policy theorem. The matched conventional Gini acquisition uses precisely
the same labeled centers, radius, minimum-evidence rule, available features
and equal query costs; it minimizes membership-weighted Gini impurity.
Readout branches can overlap because of residual budgets, so Gini memberships
are a heuristic rather than a calibrated probability distribution.
Additional conventional CART and five-nearest-neighbour (kNN) classifiers
use the same binned features and labeled samples; full-readout support uses
the same support model and every feature. CART query cost is its distinct
split features, kNN reads all selected features. These are matched baselines,
not state-of-the-art raw-feature classifiers.

The adaptive policies request at least ceil(number_of_selected_features/2)
observations before admitting a single label; they may reject earlier on
empty support. They do not acquire the target label during evaluation. No
guarantee is made that unobserved readings lie in the model, so early
admission is empirically evaluated against full-readout support; it can
admit incorrect external labels.

## 4. Frozen empirical protocol

The three real datasets are bundled with scikit-learn 1.8.0, with raw
package-file SHA-256 checked before loading. They are the
[Iris](https://archive.ics.uci.edu/dataset/53/iris),
[Wine](https://archive.ics.uci.edu/dataset/109/wine), and
[Optical Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
data (scikit-learn's bundled 1,797-digit subset, not the full UCI dataset).
No external download or paid compute was needed. The exact data hashes,
split IDs, selected label IDs, initial-training bin thresholds, feature
choices, calibrated radii, per-method exact counts and held-out prediction
trace digests are stored in the certificate. No raw data copy is redistributed.

Three fixed stratified repeat splits, seeds 22031, 22032, 22033. Per class,
floor(n/4) test records, floor(n/5) calibration records, 5 initial labeled
records (Iris/Wine) or 8 (Digits), remaining development pool. The splits
are disjoint within each repeat, not independent unique samples across
repeats; totals are repeated held-out **record exposures**. Cut thresholds
are initial-only tertiles (linear quantiles); rank features by the number
of initial opposing pairs distinguished, keep at most 4/8/12 for
Iris/Wine/Digits, respectively. Unit abstract feature costs. Pool features
are available during training, but pool targets are revealed only by the
selected label oracle. Additional training label budgets per repeat:
12 Iris, 20 Wine, 60 Digits. All active methods start from identical
initial labels and bin choices and acquire exactly their matched budget.
The full-readout calibration chooses radius from {0,1,2,3} maximizing
correct - 2*wrong, then correct, fewer wrong, smaller radius. The final
model and radius are frozen before making any test prediction.

| Dataset | Rows | Held-out exposures | Initial radius-1 pool support | WG-03 after labels | Random | Farthest-first | kNN uncertainty |
|---|---:|---:|---:|---:|---:|---:|---:|
| Iris | 150 | 108 | 201/207 | 207/207 | 201/207 | 207/207 | 207/207 |
| Wine | 178 | 129 | 92/258 | 220/258 | 173/258 | 193/258 | 160/258 |
| Digits | 1797 | 1335 | 378/2751 | 1136/2751 | 745/2751 | 625/2751 | 636/2751 |

The best non-WG pool support is tied on Iris; WG-03 covers 27 additional
Wine pool exposures compared with farthest-first and 391 additional Digits
pool exposures compared with random selection. These are *training-pool*
coverage measures at the common radius, not test accuracy or unique examples.

## 5. Held-out factual counts (all rows: correct / wrong / abstain; query count)

| Dataset | Initial WG-guided | Repaired WG-guided | Repaired matched Gini | Repaired full support | Repaired CART | Repaired kNN |
|---|---|---|---|---|---|---|
| Iris | 101/6/1; 284 | 104/2/2; 231 | 104/2/2; 225 | 92/2/14; 432 | 105/3/0; 209 | 103/5/0; 432 |
| Wine | 96/16/17; 882 | 108/9/12; 757 | 107/9/13; 727 | 89/6/34; 1032 | 109/20/0; 309 | 114/15/0; 1032 |
| Digits | 730/452/153; 11806 | 761/336/238; 12773 | 757/336/242; 12592 | 539/92/704; 16020 | 783/552/0; 7312 | 885/450/0; 16020 |

Comparing initial with repaired WG shows an improvement after additional
labels (not a matched-label-budget comparison): more correct and fewer wrong
admissions on all three datasets. The matched Gini ordering asks fewer
features on all three with similar outcomes. CART often asks substantially
fewer features, and on Digits the full-readout kNN predicts more correct
labels at full coverage. The full support gate on Digits has fewer errors but
many more refusals. The initial and repaired guided Digits models have high
error rates even among admitted records; neither is safe for unrestricted
classification. Guided queries increase on Digits after learning, decrease
on Iris/Wine. The matched-label comparison below uses the same guided inference
for all acquired label sets:

| Dataset | WG-03 coverage repair | Random labels | Farthest-first | kNN uncertainty |
|---|---|---|---|---|
| Iris | 104/2/2; 231 | 94/3/11; 320 | 105/2/1; 228 | 102/4/2; 229 |
| Wine | 108/9/12; 757 | 106/13/10; 824 | 109/9/11; 834 | 103/8/18; 859 |
| Digits | 761/336/238; 12773 | 739/403/193; 11528 | 767/403/165; 12872 | 731/383/221; 12844 |

The coverage-repair method trades off coverage, correctness, wrong admissions
and feature effort. It does not dominate every comparator. None of these
query counts measures runtime, energy, actual sensor costs or physical work.
This is self-directed **supervised active learning with a label oracle**,
not unlabelled autonomous model training, a prediction of publicity, or an
external scientific validation of the entire framework.

## 6. Reproduction and next gates

Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and scikit-learn 1.8.0:

```sh
python3.12 -m pip install numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0
python3.12 applications/external_benchmarks/discovery_learning.py --verify applications/external_benchmarks/discovery_learning_certificate.json
python3.12 -m unittest discover -s applications/external_benchmarks -p test_discovery_learning.py -v
```

[Implementation](discovery_learning.py) · [Certificate](discovery_learning_certificate.json)
· [Independent finite and accounting controls](test_discovery_learning.py).
Exact full replay and four tests passed locally (Python 3.12.16). The controls
independently check every pool marginal selected by WG-03, disjoint splits,
matched labels, true oracle labels, support increments, aggregate accounting,
Hamming-ball intersection and feature-oracle access, and the fact that extra
support can produce ambiguity instead of certainty. Frozen test outcomes
are not used for radius or acquisition selection. Additional fresh splits
or datasets are required before adjusting any rule in response to this
result. Immediate research priorities: calibrated early-admission guards,
stronger matched raw-feature active acquisition, and total operational
cost/risk measurements on new prospective physical or scientific data.
