# Relational Computing versus conventional classifiers: real chemical measurements

**Result:** exact model-relative target separation improves worst-case training
query count over a fixed static schedule, but the current exact adaptive
policy loses to the conventional greedy categorical decision tree on held-out
accuracy and mean feature count. This is a genuine external-data negative
comparison, not a proof of a general computing advantage.

## Data and protocol

Aeberhard, S. and Forina, M., *Wine* (1992), UCI Machine Learning Repository,
[DOI 10.24432/C5PC7J](https://doi.org/10.24432/C5PC7J);
[dataset record](https://archive.ics.uci.edu/dataset/109/wine).
178 real chemical-analysis examples of wines from three cultivars, each with
13 numerical attributes, no missing values. CC BY 4.0. The raw file is not
redistributed. This is an historical benchmark, not prospective or production
validation. Equal abstract acquisition cost 1 per attribute per row is
declared for an offline simulation of measurement acquisition; actual assays
may differ in unit cost, latency, noise, or be jointly acquired.

Fixed 5-fold StratifiedKFold (shuffle, seed 734). Each row is held out once.
Training-only 1/3 and 2/3 quantiles per feature discretize raw measurements to
three bins; the exact planner and all binned baselines have the same training
data, label information and bin definitions. No test labels are passed to
prediction or measurement-selection functions; labels are used in
stratification and scoring. The optimizer constructs the finite world table
from training samples only and calls the shared `recognition_completion.solve`
and independently replays each certificate with `verify`. The archive
contains every split, bin boundary, full training certificate, scoring
denominator and held-out trace digest. The test policy queries the actual
corresponding held-out feature only when requested. A nonexistent branch
abstains; a pure training leaf emits its unique target. This is a statement
about the **declared training world table**, not all reality; a held-out
example may share a signature yet have a different class.

Comparators:

- Exact optimal finite static feature set (model-relative); query all selected
  attributes and admit only a unique compatible training class.
- Standard greedy categorical ID3 using Shannon entropy, same binned world
  table and identical unseen-branch abstention semantics.
- Scikit-learn CART on the same ternary features, always predicts a class;
  query cost counts distinct features used by the reached decision path.
- RBF SVM, standard scaling, fixed C=1 and gamma=scale, same binned features
  or the full raw features (the latter retains more numerical information).
  Both consume all 13 feature readings. No tuning was done on held-out labels.
- Exact full-signature match, no extrapolation, all 13 bins acquired.

## Held-out results (all 178 rows)

| Method | Admitted | Correct | Accuracy among admitted | Total features read | Mean / row |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared exact adaptive completion | 177 | 152 | 85.88% | 567 | 3.19 |
| Shared exact static completion | 137 | 128 | 93.43% | 854 | 4.80 |
| Conventional greedy categorical ID3 | 178 | 162 | 91.01% | 470 | 2.64 |
| Conventional CART (same bins) | 178 | 166 | 93.26% | 593 | 3.33 |
| Conventional RBF SVM (same bins) | 178 | 170 | 95.51% | 2,314 | 13 |
| Conventional RBF SVM (raw data) | 178 | 174 | 97.75% | 2,314 | 13 |
| Exact full-signature match (all bins) | 3 | 3 | 100% | 2,314 | 13 |

Abstentions are not correct decisions. Shared adaptive correct fraction is
152/178 = 85.39% including abstentions; static is 128/178 = 71.91%.
The full signature baseline admits only three; its selected accuracy is
not comparable to full-coverage accuracy. Cost includes abstentions.
Per-fold **training-model** exact optimum static vs adaptive worst-case
queries = 5→4, 5→4, 4→3, 5→4, 5→4; conventional ID3 training max depths all
four. Every declared finite training-model certificate independently
replayed. The exact minimax objective is not an expected-cost or
generalization objective: lexicographic tie-breaking among optimal
worst-case policies can be poor on new data. The exact adaptive policy
reads fewer attributes than full-feature conventional SVM, but does not
beat the matched greedy ID3. A claim of improved general classical computing,
predictive accuracy, actual laboratory cost or runtime is not supported.

### Model certainty is not population calibration

All five training certificates verify exactly, but 25 of 177 admitted
held-out adaptive decisions (14.12%) are wrong. Passing an exact finite
separation proof therefore does not imply a calibrated probability 1 of
population correctness. In these data, the pure-leaf proof is a deterministic
statement about the training row catalogue, and empirical selective accuracy
is a separate measured statistic. Calibration would require a separately held
validation cohort and an unchanged final test cohort; these same held-out
rows must not serve as both calibrator and validator.

This shows an architectural distinction worth retaining: the exact planner
can **prove the limits of its declared model**, and refuse unrepresented
signatures, while flexible conventional predictors can generalize beyond the
model. Finite-model certificates cannot substitute for deployment validation
or model adequacy. A next experiment could evaluate a train-only calibrated
confidence layer, cost-sensitive expected-risk optimization and separately
held-out external data. The current results have not been used to tune
a second variant.

## Replay (Python 3.12.16, NumPy 2.3.5, scikit-learn 1.8.0)

Run from the shared completion implementation directory.
```sh
curl -fsSL https://archive.ics.uci.edu/ml/machine-learning-databases/wine/wine.data -o /tmp/wine.data
echo '6be6b1203f3d51df0b553a70e57b8a723cd405683958204f96d23d7cd6aea659  /tmp/wine.data' | sha256sum -c
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3.12 relational_classical_wine.py /tmp/wine.data > /tmp/relational_classical_wine_replay.json
python3.12 -m unittest -v relational_classical_wine_tests
```
`relational_classical_wine_result.json` is the executed result. Version and
source hashes are included. Six controls cover bin thresholds, unknown
branches, greedy early stopping, conflicting/absent matches, explicit
abstention accounting and altered dataset refusal.
