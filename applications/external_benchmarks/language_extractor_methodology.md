# Raw-language relational extraction — independent parser pilot (20 December 2026)

The preceding HANS result relied on supplied constituency trees; we now
generate English dependency trees directly from original sentences using
spaCy 3.8.11 / en_core_web_sm 3.8.0. This is a recognizer over a declared
restricted grammatical carrier, not a full natural-language reasoner or
a Sanskrit grammar engine. The parser is a conventional trained model.

## Typed adapter and decision

A single declarative clause maps to a typed atom with subject/agent, verb
lemma, patient or attribute, tense, progressive/perfect aspects, particles,
locative and manner attachments, and polarity. Exactly identified direct
active and agent-explicit passive forms normalize to the same relation.
Determiner class, number and nominal modifiers remain in the signatures.
Unresolved pronouns, quantifiers, modality, coordination, embedded reports,
complex nominal phrases and unsupported constructions abstain. Adjuncts are
retained rather than erased. The narrow adapter makes no lexical-synonym
inferences.

Each paired premise is handled as the declared local source for that NLI
record; the hypothesis is a claim. The existing four-state
`scoped_relational_reasoning.question_gate` is directly reused. Only
support or refutation yields a binary decision; unrelated typed atoms,
unsupported extractions and all other states abstain rather than committing
to a neutral label. The demo assumes same-referent alignment of matching
nominal signatures within each pair. That assumption is particularly
important for indefinite noun phrases and is not generally warranted across
independent documents. Even an exact negative/positive match therefore
makes a conditional sentence-pair decision, not a free-standing world
contradiction. Automatic extraction and lexical alignment are not proofs
of reference, factuality or parser correctness.

This adapter accepts only the observed restricted declarative scope. It
does not yet parse questions into presuppositions (explicit question marks
are refused), interpret unrestricted scope, or serve Hindi/Sanskrit. No
raw evidence or models are bundled.

## Frozen-rule evaluation

Rules written before looking at test labels or predictions; no training
or test-label optimization performed on the adapter. The official direct
SICK ZIP link (DOI [10.5281/zenodo.2787612](https://doi.org/10.5281/zenodo.2787612))
returned HTTP 403, so we use the pinned public research mirror
[kkalouli/SICK-processing@0848f4a/SICK.txt](https://github.com/kkalouli/SICK-processing/blob/0848f4aec60870122a4ca18de08ba0e25f6f9a75/SICK.txt),
SHA-256 checked in code. SICK consists of human-annotated compositional
inference pairs constructed from image/video descriptions; it is not a
corpus of arbitrarily sampled free conversation. The archive license
restricts use; do not redistribute it here. Select all rows marked TEST.
Input fields are sentence_A and sentence_B; labels and row IDs are only
used in scoring/traces. Additional diagnostic repeats the already known
XNLI English test split; this is retrospective, not a second blind
independent validation.

| Corpus | Pairs | Both parsed | Gate decisions | Correct decisions | Coverage |
|---|---:|---:|---:|---:|---:|
| SICK test | 4,906 | 791 | 142 | 142 | 2.89% |
| XNLI English test | 5,010 | 2 | 0 | not estimable | 0% |

SICK: 53 entailment and 89 contradiction decisions; zero observed error.
4,764 abstentions are **not** correct classifications. The strict lexical
baseline (unordered lowercased token sets exactly equal, or differing
only by 'not') covers 188 of 4,906 overall and matches 175 labels (93.09%).
On the same 142 gate-selected records it covers 77, all correct; the other
65 have no lexical decision. Both methods select different subsets; this
does not establish superiority or universal precision. XNLI is a strong
negative result: real automatic dependency extraction is not enough to
enable broad raw-language admission. More complex scope, coreference,
event alignment and relation extraction are the next bottlenecks.

## Independent reproduction

Run from this directory under Python 3.12. Install third-party packages
in an isolated environment; the stdlib proof layer remains unchanged.

```bash
python3.12 -m venv /tmp/rkf-extractor-venv
source /tmp/rkf-extractor-venv/bin/activate
python -m pip install spacy==3.8.11
curl -fL https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl -o /tmp/en_core_web_sm-3.8.0-py3-none-any.whl
echo '1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85  /tmp/en_core_web_sm-3.8.0-py3-none-any.whl' | sha256sum -c
python -m pip install --no-deps /tmp/en_core_web_sm-3.8.0-py3-none-any.whl
curl -fL https://raw.githubusercontent.com/kkalouli/SICK-processing/0848f4aec60870122a4ca18de08ba0e25f6f9a75/SICK.txt -o /tmp/rkf-sick.tsv
curl -fL https://dl.fbaipublicfiles.com/XNLI/XNLI-1.0.zip -o /tmp/rkf-xnli.zip
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python language_extractor_spacy.py /tmp/rkf-sick.tsv --xnli /tmp/rkf-xnli.zip > /tmp/rkf-extractor-result.json
python -m unittest -v language_extractor_tests
```

Parser and accepted inputs pinned in code. The executed environment used
NumPy 2.5.5 and thinc 8.3.11; fully locking transitive dependencies remains
an additional replay-hardening step.
The result JSON retains script/dataset hashes, counts, rejection reasons
and prediction/representation trace digests without including raw text.
Ten controls passed: passive/active, progressive passive, explicit negation,
role reversal, tense mismatch, modality, adjunct retention, embedded
speech, quantifiers and question rejection.
