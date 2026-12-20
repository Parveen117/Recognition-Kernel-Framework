# Model adequacy on real optical digit measurements

## Scope and source

This experiment asks whether a classifier whose declared label family
excludes some real examples can refuse to assign an in-family label.
It uses the actual 1,797 8-by-8 optical digit images distributed as
[scikit-learn load_digits](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html),
a copy of the UCI optical handwritten-digit test data, with 64 integer
pixel features and ten labels. This is retrospective benchmark analysis,
not deployment. No raw data is included here.

With Python 3.12.16, NumPy 2.3.5 and scikit-learn 1.8.0, the SHA-256 of
little-endian int16 feature rows followed by little-endian int16 target
vector, both canonical C-order bytes, is
`cb36c1e6760294f1398c6cccb1c255888f369dab86ab4f9b5e70dafae09b4779`.
The implementation checks this exact digest.

## Protocol

Five predetermined model families exclude labels (0,1), (2,3), (4,5),
(6,7), and (8,9) respectively. Each family trains only on the other
eight labels, with a fixed 60/20/20 stratified fit/calibration/in-family
test split. All the excluded-class rows are held entirely outside fit
and calibration. Every OOD image is evaluated once against a family
that cannot represent its digit label. In-family evaluations repeat
some images across different models and are **not independent**.
Labels enter test decisions only for final scoring; true labels are
used to construct the predeclared held-pair/stratified cohorts.
Every method sees the same 64 pixels, training cohorts, and held-out
evaluation cohorts. No OOD examples or test scores fit any threshold;
no post-result model or threshold tuning is reported.

For score values on a calibration population of size n, define the
integer conformal rank ceil((n+1)(1-0.1)). If the rank exceeds n,
use an unbounded threshold. Otherwise take that score in ascending
order. Equality is accepted. This exact rank convention is used
for both conventional rejection thresholds and the per-class
support tests below.

Comparators:

- Forced multinomial logistic classifier (C=1, scaled images /16),
  commits a class in every case even if not in the declared family.
- Same logistic model, rejects when its maximum posterior confidence
  is below the threshold from known calibration only. Confidence
  nonconformity is quantized consistently to integers at 1e-6.
- Global nearest-distance baseline: integer squared L2 distance
  to the third-nearest known training example, with a globally
  calibrated threshold, and predicts the nearest known label if
  accepted.
- **Class-conditioned support-set adequacy adapter:** for every known
  digit separately, compute its third-nearest training distance
  and compare to a threshold calibrated on examples of that known
  label. Retain every supported class. Empty set -> model not
  adequate for commitment; more than one -> unresolved; exactly
  one -> conditional candidate for commitment.

All use the same pixels. Distance is a conventional integer metric
and class-conditional conformal sets are established statistical
methods. This is an integration experiment for a relational admission
contract, not a claim to invent or outperform those methods. Calibrated
distance/local support are not general proofs that an input belongs
to the model. Marginal/label-conditional coverage requires the stated
exchangeability and fixed score law; it does not imply confidence
conditional on singleton admission, OOD detection, or semantic truth.

## Measured results

Aggregate across all five fixed holdout families (1,440 in-family
evaluations and 1,797 out-of-family cases):

| Method | ID commitments | Correct ID commits | OOD wrong commitments | OOD commit rate |
|---|---:|---:|---:|---:|
| Forced logistic classification | 1440 | 1401 | 1797 | 100.00% |
| Calibrated logistic confidence | 1275 | 1272 | 570 | 31.72% |
| Global calibrated nearest-distance | 1289 | 1283 | 53 | 2.95% |
| Class-conditioned support-set gate | 1181 | 1177 | 159 | 8.85% |

The support-set adapter additionally retains the correct ID class in
1306/1440 sets, including ambiguous sets. Its ID population includes
130 empty sets and 129 ambiguous sets. On OOD cases, 165 had at least
one candidate, of which 159 singleton candidates were wrong family
commits. Six ambiguous OOD cases defer rather than commit.

The main result is the importance of judging the **family** of
possible answers before forcing one. A calibrated support-set gate
reduced out-of-family commitments relative to forced logistic
classification and confidence-only rejection. However **the matched
conventional global distance baseline outperformed this gate both in
ID commitment count and OOD false commits**. This is explicit negative
comparative evidence, not a broad OOD or accuracy breakthrough.
The simple conventional global distance method should remain an
available engine/gate in the architecture.

No guarantee is made outside these particular digit holdouts. Rejecting
an example does not prove the family is objectively false, and accepting
does not prove a particular example is known. Challenge categories are
deliberately artificial label-family mismatches; other shifts require
further independent evaluation.

## Replay

From the containing directory, with the stated Python dependencies:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3.12 model_adequacy_real_digits.py > /tmp/digits_replay.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3.12 model_adequacy_real_digits.py --verify model_adequacy_real_digits_result.json
python3.12 -m unittest -v model_adequacy_real_tests
```

Six tests and full deterministic re-execution passed locally. The
archive includes dataset pin, fold split digests, threshold quantiles,
per-fold and total counts, and decision-stream digests. Matching a
certificate requires re-execution; its result hash alone does not
certify external truth. These are finite retrospective benchmark counts.
