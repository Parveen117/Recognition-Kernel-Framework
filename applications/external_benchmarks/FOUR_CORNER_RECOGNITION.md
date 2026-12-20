# Role-sensitive four-corner recognition (experimental)

This prototype combines a kāraka-inspired distinction between semantic agent and
patient, a four-state evidence calculus inspired by the catuṣkoṭi, and the
existing Recognition Kernel discipline of scoped admission, provenance and
retained obligations. It does not claim to reconstruct Nāgārjuna's philosophy
as a truth table or to implement the complete Aṣṭādhyāyī. Four-valued evidence
semantics and semantic-role analysis also have established precedents.

## Semantics

A claim is a typed relation (agent, verb, patient, tense, polarity). The question
or proposed answer specifies the claim, not its evidence. Exact matching of the
relation is necessary in this narrow adapter. Explicit affirmed and negated
versions of that relation provide independent support/refutation witnesses.
The two witness sets produce four states:

| Support | Refutation | State | Default action |
|---|---|---|---|
| yes | no | support only | admit scoped |
| no | yes | refute only | refute scoped |
| yes | yes | both | review conflict |
| no | no | neither | abstain |

The authority allowlist must be externally curated; membership is not a proof
of the source's truth. A relevant elided record carries an unresolved obligation
and blocks admission; undeclared source records also force review. Distinct
claims cannot inherit support from a contradiction. Evidence ordering does not
change the certificate. SHA-256 binds canonical inputs and decision, not
independent truth or authenticity of sources. A persistent trusted ledger
would be needed to detect deletion of a record entirely.

The existing Artificial-intelligence repository's
ai_trust_enablement/paninian_elision_ledger.py at
454f3b19725b61f17d1ad8489a6491939f5f673f was replayed locally alongside this
gate: a positive record and an elided conflicting record with a carried
obligation yielded structural ADMIT in the existing ledger and semantic review
in this prototype. Structural admission is not evidence of claim correctness.
This module is a standalone experimental adapter, not yet wired into the
production AI or the Sanskrit grammar engine. The grammar project documents
its actual coverage in research/panini_grammar/COMPLETION_MAP.md.

## External evaluation: HANS

Source: https://github.com/tommccoy1/hans/tree/7299f6f657089ce06a0f98e7e81f8d0f5b7741ce
Paper: McCoy, Pavlick and Linzen, "Right for the Wrong Reasons" (ACL 2019).
The 30,000 labeled pairs are synthetic linguistic challenges, not naturally
occurring conversation or hallucination data. Uses dataset-provided English
constituency parses, not gold labels as inference inputs. A hand-written strict
active/passive transitive adapter admits only the supported shapes; definite
noun phrases are assumed to denote the same referents within each HANS pair.
No training was performed. This is a retrospective challenge test, not a blind
prospective evaluation. Historical published BERT predictions are mapped from
three NLI labels to entailment versus non-entailment (neutral and contradiction
both map to non-entailment); this is not a comparison to contemporary LLMs.

| Comparator | Correct, same 3,000 pairs | False support, 2,000 non-entailments |
|---|---:|---:|
| Lexical subset | 1,000 | 2,000 |
| Historical BERT | 1,001 | 1,999 |
| Role-sensitive gate | 3,000 | 0 |

Coverage is 3,000 / 30,000 (10%): 1,000 subject/object swaps, 1,000 misleading
passives, 1,000 entailing passives. Other 27,000 pairs are outside the adapter
and not scored as correct or false. The result is not 100% accuracy on HANS.
HANS only measures binary entailment and non-entailment; it does not benchmark
explicit refutation or conflict. Those four-state behaviors are separate
synthetic unit controls (12 passed on Python 3.12). A role reversal does not
mean the reverse is false; it only lacks entailment from that premise.

Reproduce from the two upstream files (recorded SHA-256 in JSON):
```sh
python four_corner_recognition.py heuristics_evaluation_set.txt bert_preds.txt > replay.json
python -m unittest -v test_four_corner_recognition
```
See four_corner_result.json for all subcases, source fingerprints and trace
digest. Next: automatic parser with held-out grammar families, question
presupposition and scope checks, Sanskrit/bilingual adapter against documented
grammar profiles, and a blinded multi-source natural corpus with explicit
support, refutation, conflicting and missing evidence. Compare to current
NLI/LLM and matched evidence/compute baselines with coverage-risk curves.
