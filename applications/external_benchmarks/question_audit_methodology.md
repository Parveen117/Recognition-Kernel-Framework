# Raw-language question audit: CREPE, a negative validation result

**Status: research pilot; not a fact-verification or deployment certificate.**

CREPE (Yu et al., ACL 2023, https://aclanthology.org/2023.acl-long.583/) contains naturally occurring information-seeking Reddit questions and labels for false presuppositions. Twenty-five retrieved English Wikipedia passages per question are provided. The pilot uses the authors' across-time splits via the mirror https://huggingface.co/datasets/tasksource/CREPE at revision `cd11ed2eb5b93c3cd9bd4f2a6255e4adee7c658f`, not gold presupposition/correction strings, comments, generated answers or hand-supplied grammatical parses.

Train 3,442 questions (20 disputed entries excluded; 907 positives), dev 2,000 (544 positives), held-out test 3,004 (751 positives). Input at inference is question text and (integrated comparator only) retrieved passages. Train labels fit the classifier; dev labels select operating points; test labels score frozen predictions. IDs are checked for cross-split overlap.

Two paired, class-balanced regularized logistic models: same train-only question word/bigram TF-IDF and structural cue features, versus adding local passage lexical overlap, positional anchor order, negation/modality cues and coverage. This is a weak approximation to relational recognition, not Pāṇini parsing or four-valued semantic entailment. The four lexical candidate states merely indicate sentence-level same-polarity / contrast cues above 65% question-content-word coverage; neither state means no matching lexical cue, **not** that the question is valid. Neither contradiction nor support can be proven by co-occurring words. We classify review priority only.

| Held-out test metric | Question-only | Integrated question + retrieval |
|---|---:|---:|
| Average precision | 0.4261 | 0.4239 |
| ROC-AUC | 0.6942 | 0.6938 |
| F1, max-dev-F1 setting | 0.4784 | 0.4685 |
| False-premise recall | 71.37% | 58.85% |
| Normal-question false positive rate | 42.34% | 30.80% |
| Precision | 35.97% | 38.91% |

At an alternative dev-selected high recall (~90%) setting, integrated test recall reaches 93.21%, but false-positive rate reaches 76.12% (question-only recall 90.68%, FPR 73.19%). This is not a deployable false-premise detector. Majority-normal accuracy is 75%, and accuracy is not our selection objective. Integrated retrieval does not improve AP/F1 over the matched question-only baseline. On test, 2,722/3,004 have neither strong lexical cue; this documents the severe alignment/retrieval bottleneck. This evaluation does not show that the HANS/ProofWriter results generalize to unrestricted questions.

Natural-language semantic role extraction, presupposition scope, coreference, evidence retrieval/ranking and genuine entailment remain open gates. A future detector should be compared against current models with matched evidence and evaluated jointly for selective risk and coverage using independent frozen splits; this small retrospective pilot is not blind prospective validation and has no modern LLM comparator. English-only, not Sanskrit or multilingual evaluation.

Replay (Python 3.12.16, scikit-learn 1.8.0, SciPy, NumPy):
```bash
for split in train dev test; do
  curl -fsSL "https://huggingface.co/datasets/tasksource/CREPE/resolve/cd11ed2eb5b93c3cd9bd4f2a6255e4adee7c658f/${split}.jsonl" -o "question_audit_${split}.jsonl"
done
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python question_audit_crepe.py question_audit_train.jsonl question_audit_dev.jsonl question_audit_test.jsonl > question_audit_result.json
python -m unittest -v question_audit_test
```
Exact dataset SHA-256 hashes, all confusion counts, both dev operating points, and prediction digest are in `question_audit_result.json`. Unit tests check candidate states and absence of gold annotations from inference input. Do not bundle the dataset in the repository.
