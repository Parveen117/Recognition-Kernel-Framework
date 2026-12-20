# Relational intelligence — scoped inference and signed proof replay

Experimental continuation of FOUR_CORNER_RECOGNITION.md. This changes the
objective from classifying an answer to certifying a scoped proposition.
Two interoperable reasoning components share the four-way admission distinction:
supported, refuted, conflicting, and undetermined. A question/prompt is not a
source of evidence. This is an engineering integration and not a claim that
four-valued logic, finite model checking, semantic-role analysis, or signed Horn
inference are novel inventions. Nor is it an exact formalization of Nāgārjuna.

## 1. Scope-aware relational layer
`scoped_relational_reasoning.py` compiles a restricted supplied constituency
tree into a finite propositional expression over typed relational atoms.
Conjunction, disjunction, conditional scope, explicit negation, passive voice,
relative clauses, and selected factive/nonfactive embeddings are distinguished.
An externally declared authority set admits only supplied evidence records;
a missing/elided record blocks commitment. Each source is evaluated separately:
support plus refutation becomes conflict, and an inconsistent source cannot
vacuously entail arbitrary claims. Enumerating all assignments up to 12 atoms
provides either a witness or countermodel relative to the compiled expression.

The semantics are intentionally restricted: identical noun heads within a HANS
pair denote the same referents, some conjunctions are distributive, modifiers
are projected only as allowed by the adapter, temporals are approximated,
and some embeddings are represented as opaque atoms. This is not general NLI,
not a parser for unrestricted language, and not a native execution of the
Sanskrit engine. Unsupported shapes return no result. "Not entailed" is not
automatically false. "Before" does not necessarily assert the subordinate
event (e.g. a patient died before receiving a remedy). The conservative rule
therefore knowingly misses certain HANS positive examples; do not optimize it
by assuming all before-clauses are factual.

### HANS replay (retrospective, supplied parses)
Upstream: https://github.com/tommccoy1/hans/tree/7299f6f657089ce06a0f98e7e81f8d0f5b7741ce
Source paper https://aclanthology.org/P19-1334/ (McCoy et al., 2019).

- 30,000 synthetic sentence pairs; 15,000 entailments and 15,000 non-entailments.
- Previous role-only gate covered 3,000; new scope adapter covers 28,799
  (95.997%). It admits 14,355 of 15,000 gold entailments (95.7% of all).
- On the covered population: 28,556/28,799 correct binary entailment decisions
  (99.156%), 243 missed entailments, no false admissions among 14,201
  covered non-entailments. 1,201 pairs unsupported, not counted correct.
- Historical BERT predictions on the *same* 28,799 pairs: 15,824 correct
  (54.95%). BERT is historical, not a contemporary-model comparator, and
  the relational gate has access to supplied parses. This is a retrospective
  grammar-family engineering exercise; no claim of blind generalization.
- All subcase counts, rejected shapes, error examples, input hashes and
  certificate-trace digest are in scoped_result.json.

```sh
python scoped_relational_reasoning.py heuristics_evaluation_set.txt bert_preds.txt > scoped_replay.json
```

## 2. Independent reasoning corpus: ProofWriter OWA
`signed_rule_recognition.py` computes least finite closure of independent
positive/negative literals under explicitly provided universally grounded
Horn rules. The closure does not infer absent literals are false, does not
allow a cycle to bootstrap itself, and retains conflicting literals without
classical explosion. The independent verifier replays all derivation steps
against input facts/ground rules, then checks closure completeness. A query
must be ground. This is ordinary signed forward chaining with a replay
certificate and an explicit open-world admission contract, not a new proof
system. Rules are assumed authoritative within the declared theory;
the adapter does not validate real-world truth of rules.

Source: Tafjord, Dalvi and Clark, ProofWriter (2021), https://arxiv.org/abs/2012.13048.
Data adapter: https://huggingface.co/datasets/rlhf-and-friends/proofwriter
OWA/test, fixed offsets 0,1200,...,12000, 100 records per page. Sample selected by
index rather than question labels; it is not the entire test set or a random
sample. Input fields are the export's structured facts, rule premises,
conclusions and query. Gold answer used only for scoring; proof graphs,
proof text, labels and question difficulty do not enter inference.
The export uses ~ for explicitly negative rule premises in the OWA configuration;
normalized to the negative sign after inspecting initially rejected inputs.
Do not use this convention for closed-world negation-as-failure.
The benchmark is synthetic with exact structured input, not human question
understanding, not real-world factuality, and not an independent validation of
the extraction pipeline. Both languages and natural prompt parsing remain open.

| Result | Count |
|---|---:|
| Sampled theories / verified complete closure | 1,100 / 1,100 |
| Sampled questions / correct | 9,192 / 9,192 |
| Supported / explicitly refuted / unknown | 2,500 / 2,500 / 4,192 |
| Direct-fact-only same-input baseline correct | 6,392 / 9,192 |
| Depth-5 subset correct | 2,100 / 2,100 |
| False support / false refutation | 0 / 0 |

ProofWriter provides no "both" label here; conflict is tested separately.
The exact source page digests and aggregated trace hash are in
signed_rule_result.json. The input export may change in future; check hashes
before comparing. Example replay:
```sh
mkdir -p proofwriter_pages
for offset in 0 1200 2400 3600 4800 6000 7200 8400 9600 10800 12000; do
  curl -fsSL "https://datasets-server.huggingface.co/rows?dataset=rlhf-and-friends%2Fproofwriter&config=OWA&split=test&offset=${offset}&length=100" -o "$(printf 'proofwriter_pages/page_%05d.json' "$offset")"
done
python signed_rule_recognition.py proofwriter_pages/*.json > signed_rule_replay.json
python -m unittest -v test_scoped_relational_reasoning test_four_corner_recognition
```

28 local tests passed in Python 3.12: 16 new scope/proof controls and 12 prior
four-corner controls. New controls include planted certificate corruption,
missing derivation, contradictory evidence, negative premise, conditional
branch, no circular self-support, elision, and explicit prompt-origin rejection.
A digest is a reproducibility check, not a cryptographic attestation by a
trusted independent authority.

## 3. Next falsification milestone
Freeze both adapters and results. Test automatic parse and relation extraction
on a new, blinded natural-language benchmark including false-premise questions,
cross-source conflict, time/referent changes and multilingual examples.
Compare against conventional NLI/LLM and symbolic solver baselines with the
same evidence and parsing privileges. Report both selective risk and coverage.
Connect documented finite Pāṇini Sanskrit profiles only where the grammatical
derivation is actually executable. Do not claim self-learning from these
deterministic rules, or general hallucination elimination from these tests.

## 4. Raw-language validation (completed 20 December 2026)

The frozen proof core was followed by raw-text diagnostics; these are separate
from the typed benchmarks and are not counted toward proof verification.

- [CREPE question audit](question_audit_methodology.md): 3,004 held-out
  naturally occurring questions. Adding retrieved sentence-level relation
  cues did not improve average precision (0.4261 to 0.4239) or F1
  (0.4784 to 0.4685) against the matched question-only classifier.
- [English/Hindi XNLI](multilingual_recognition.md): 10,020 raw test pairs.
  The strict adapter covered only one pair. A separate dev-trained surface
  cue classifier improved over its matched lexical baseline (English:
  46.29% to 53.77%; Hindi: 42.83% to 52.87%), but high-confidence errors
  remain. It is not a proof-producing model.

These are explicit extraction and grounding failure findings. The typed
proof engine cannot be promoted to a general hallucination detector until
independent semantic extraction, evidence alignment and scope validation
close. Do not interpret an abstention as a correct classification.

## 5. First executable walkthrough

From the repository root, no third-party packages or data downloads needed:

```sh
python3.12 applications/external_benchmarks/relational_intelligence_demo.py
python3.12 applications/external_benchmarks/relational_intelligence_demo.py --json
```

The demo uses a synthetic grid scenario with a manually declared causal
presupposition. It distinguishes co-occurrence, explicit support, refutation,
conflicting reports, an unavailable record and a prompt assertion; it also
replays a separate declared notification rule. The JSON includes a countermodel,
explicit evidence records, signed proof steps and a content hash. This is an
illustration, not a field trial or automatic interpretation of the question.

## 6. Automatic language extraction and target completion (20 December 2026)

- [Automatic dependency recognition](language_extractor_methodology.md) reuses
  the conventional spaCy English parse model and compiles a restricted scope
  into the existing four-state reasoning gate. The separate SICK held-out
  test reaches 142/142 correct decisions, 142/4,906 covered; the diagnostic
  English XNLI test has 0/5,010 coverage. The adapter neither proves identity
  across documents nor processes unrestricted questions or Sanskrit.
- [Recognition Completion](RECOGNITION_COMPLETION.md) certifies whether
  compatible alternatives agree on a target and constructs minimum-cost
  static or adaptive probes for a finite declared readout catalogue.
  It is a bounded operational adapter of the framework's prior memory
  question, not a new universal mathematical theorem.
- [Relational Quantum Calculator](https://github.com/Parveen117/quantum-classical-provisional/blob/master/native_relational_qc/RELATIONAL_QUANTUM_CALCULATOR.md)
  replays exact native Clifford+T expectations for the eight declared GHZ
  phase hypotheses. The same generic completion planner reproduces its
  minimum in [the bridge record](completion_quantum_bridge_result.json).
  Ideal distribution queries and physical hardware shots are distinct.

## 7. Relational Computing reference architecture

[Comparative validation and end-to-end controller](RELATIONAL_COMPUTING.md) add named probes, ordered source records, budgets, scoped decisions, optional statistical calibration and replay. Exact majority computation matches an optimized conventional baseline; real Wine heldout evaluation loses to a conventional ID3 tree. Quantum-derived finite-shot experiments show a limited in-family query-cost tradeoff but severe model-mismatch failures. These comparisons identify the next model-adequacy gate, not general computing superiority.
