# Raw-language validation: XNLI English and Hindi

This is a diagnostic **negative result for current proof coverage**, plus a separate statistical probe. The prior HANS benchmark used supplied parses; here only original raw premise/hypothesis strings are used. XNLI is an external, human-annotated/crowdsourced NLI benchmark covering multiple genres, with human-translated test pairs. Source: Conneau et al. (2018), [XNLI official project](https://github.com/facebookresearch/XNLI), [paper](https://aclanthology.org/D18-1269/). English originals and Hindi translations are paired rather than independent populations.

Use the full XNLI 1.0 test split for English and Hindi (5,010 each; balanced labels), with original `sentence1` and `sentence2`, **no supplied parse, tokenized column, proof, entailment label or label-derived representation**. Labels enter evaluation only. The archive is obtained from https://dl.fbaipublicfiles.com/XNLI/XNLI-1.0.zip and pinned by SHA256 in code and outputs.

## 1. Strict string/role gate (no training)

The hand-written adapter tests exact declarative identity and simple scope-restricted copular pairs with preserved subject/predicate or Hindi core token sequence, exact tense/copula, and explicit polarity. It refuses coordination, modals, unknown constructions and unaligned relationships. A contradiction label has limited NLI meaning relative to the premise, not proof of real-world truth. The rules were set before evaluating gold labels. It is a prototype surface heuristic, **not** a Pāṇinian derivation or a sound full semantic parser.

| Language | Covered/test | Correct on covered | Abstained |
|---|---:|---:|---:|
| English | 0 / 5,010 | not estimable | 5,010 |
| Hindi | 1 / 5,010 | 1 / 1 | 5,009 |
| Combined | 1 / 10,020 | 1 / 1 | 10,019 |

The matched lexical heuristic got the one covered case correct as well. No reliable precision or comparative advantage can be inferred from one decision. Raw-language certification is therefore the bottleneck, not the typed closure engine. We explicitly report this result rather than folding abstentions into accuracy.

## 2. Separate statistical linguistic-cue probe (not a proof gate)

Two logistic regression models per language, fixed C=1 with standardized features; fitted to official dev split (2,490 pairs/language) and scored on test. Baseline uses token count and unordered overlap; added cues include ordered sequence alignment, bigram/edge overlap, negation/number/scope markers and simple copula extraction. No test-label tuning, no multilingual model, no translation training, no precomputed parse. These cues are heuristic signals only; adding them does not make a reasoning certificate.

| Language | Lexical baseline test correct | + relational surface cues |
|---|---:|---:|
| English | 2,319 / 5,010 (46.29%) | 2,694 / 5,010 (53.77%) |
| Hindi | 2,146 / 5,010 (42.83%) | 2,649 / 5,010 (52.87%) |

Fixed uncalibrated model-confidence threshold 0.8: English 91/109 correct (2.18% coverage; 18 errors), Hindi 50/61 correct (1.22% coverage; 11 errors). Lexical baseline has identical accuracy on the relational probe's selected subsets. High-confidence error persists; **neither is production-safe nor a replacement for the proof gate**. Full-test relational probe false entailments: 924 English, 1,027 Hindi. These simple supervised baselines are not comparisons with modern language models. The corpus has no conflict/both label.

## Reproduction

```sh
curl -fLS https://dl.fbaipublicfiles.com/XNLI/XNLI-1.0.zip -o xnli-1.0.zip
python multilingual_recognition.py xnli-1.0.zip > multilingual_recognition_result.json
# Separate, optional statistical probe (Python 3.12, numpy, scikit-learn 1.8.0)
python multilingual_recognition_stats.py xnli-1.0.zip > multilingual_recognition_stats.json
python -m unittest -v multilingual_recognition_test
```

The exact output artifacts record counts, hashes and threshold populations.
Next falsification milestone: acquire independent automatic multilingual semantic extraction with scope/referents, then compare selective risk–coverage under blind evaluation. Do not claim unrestricted Sanskrit/Hindi/English proof-carrying inference from the supplied-structure experiments.
