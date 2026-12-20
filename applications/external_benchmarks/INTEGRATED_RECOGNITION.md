# Integrated recognition: task, question, evidence and answer

Follow-on to PR 6 external benchmarks. Prior Summary test (900 responses)
is frozen and excluded from this experiment; no claim of improvement on it.
This experiment uses the previously unscored RAGTruth QA and Data2txt official
test tasks. Source dataset and hashes unchanged from the preceding benchmark.
No semantic inference model, autonomous self-learning or answer certification
is claimed; the current prototype uses supervised lexical relational features.

## Construction
Engineering carrier consists of (task, question/instruction, ordered source
units, ordered answer claims, local and global readouts), with explicit source
and task provenance. This is a classical data carrier, not an identification
of the full native lambda-space. The candidate extends the global feature
readout with local claim/evidence alignment, local numeric co-occurrence,
negation disagreement, global-vs-local support difference, typed null-path
obligations for structured data, and question/prompt consistency. Dropping the
new channels recovers exactly the original global feature vector (zero
projection); this is an identity on the defined carrier, not a universal
truth criterion. The fitted classifiers do not necessarily specialize to
each other because their learned parameters differ.

Question/instruction and source are separate: prompt text cannot confer
factual evidence merely by asking a loaded question. The code removes
passage ordinal markers and uses nonnumeric structural list-item markers,
so metadata indices do not become factual quantities. Data2txt nulls
are not substituted with positive facts. This is still lexical heuristic
matching; pronouns, synonyms, semantic entailment, multi-hop and scope
of negation remain open.

## Fixed evaluation
RAGTruth c103204b9ce28d6bbad859304bf30de72b8ed8fe. Input pins enforced in
code. Follow README.md download steps; use Python 3.12.16, numpy 2.3.5,
scikit-learn 1.8.0. Run from this directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3.12 integrated_recognition.py source_info.jsonl response.jsonl > replay_integrated.json
python3.12 -m unittest -v test_integrated_recognition
```

Train/calibration use official training tasks with deterministic SHA256
source-level 80/20 allocation. Fit 11,815 responses / 1,990 sources;
calibration 3,127 responses / 525 sources; test 1,775 responses /
300 sources (QA 875, Data2txt 900). Source sets disjoint. All 173
non-good-quality responses excluded; prior 900 Summary test excluded.
Positive means any annotation not marked implicit_true. No examples
removed based on results. Test labels were not used for fitting or threshold
selection. Before reading scores an ordinal-metadata defect in the first
implementation was corrected and scoring replayed; first-run output not
used in model selection. All feature choices and hyperparameters in the
checked-in version fixed before inspecting metrics.

Four comparisons: answer-only word/bigram TF-IDF logistic regression;
global evidence overlap HistGradientBoosting; same classifier adding
local relation features; same classifier adding question/prompt features.
These are engineering baselines, not a comparison against the strongest
published entailment systems. All share identical examples and labels.
Two operating points learned only on calibration: balanced accuracy and
at least 95% empirical recall. Pooled thresholds can behave differently
across domains; no test-time tuning or domain-specific thresholds.

## Results
Official QA/Data2txt test, 698 positive, 1077 negative.

| Model | AUROC | AP | Recall (balanced) | FPR (balanced) | Balanced accuracy |
|---|---:|---:|---:|---:|---:|
| Answer-only TF-IDF | .8619 | .8157 | 76.22% | 17.92% | 79.15% |
| Global evidence | .8594 | .7808 | 81.23% | 27.21% | 77.01% |
| Local relations | .8675 | .8000 | 80.95% | 21.91% | 79.52% |
| Integrated | .8680 | .8112 | 81.81% | 23.12% | 79.34% |

At the recall95 calibration point, integrated test recall 97.56% with
64.44% FPR, 681 TP, 694 FP, 383 TN, 17 FN. Local relations without
question achieves 97.99% recall / 62.86% FPR; answer-only 96.70% /
76.32%. The integrated model does not meet the 95% recall / 10% FPR
target. Important negative result: the question/prompt channel adds only
small pooled AUROC gain and does not improve balanced accuracy or the
high-recall operating point over local relations. QA AUROC drops relative
to global evidence; gains are task-dependent. No breakthrough or
statistically significant superiority is established. No comparison to
the earlier 900 Summary result is valid due to task/population change.

Six direct Python controls passed: swapped number-binding (global
feature collision, local features differ), question not evidence,
null/indices not facts, passage index not fact, calibration thresholds,
stable source split. Original PR evidence unchanged. Broad CI not run.

Next: semantic relation/entailment model and stronger NLI baseline; train
and calibrate domain-specific policies without reading this test, then
evaluate on a genuinely new external held-out dataset. Report source-cluster
uncertainty; separate review rate and false clear risk. A self-learning
claim requires externally arriving labels, locked predictions and
prequential comparison; intentionally not part of this experiment.
