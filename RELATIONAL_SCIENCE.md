# Relational Science — science you can execute and challenge

**A scientific claim should travel with the evidence needed to check it.** The Recognition Kernel programme investigates how typed relations, observation, information retention and recognition can connect mathematics, computing, language, physics and applications. Its proposed organising architecture — **Relational Science** — makes the verification of a claim an executable part of communicating the claim itself.

This is a reader's guide and an integrated research direction, not a claim to have replaced scientific method, invented formal verification, or proved all proposed theories. Explore the [current research results](LATEST_VERIFIED_RESULTS.md) and [public repository map](PUBLIC_REPOSITORY_MAP.md).

## The idea in one minute

Imagine that two experiments, two computations or two historical sequences produce the same recorded final number. Does that make them equivalent? No: an unrecorded difference may change a future decision. Relational recognition asks **which distinction matters for the target, and what evidence can preserve or recover it?**

Software can test this question independently of a physical experiment. Exact mathematical derivations and finite computations can be tested in their declared formal domains. Code can also predict what a physical experiment should observe. These are different kinds of validation, and the physical claim must still be tested against independently obtained measurements.

GitHub commits pin a specific version of the research. A verifier can recompute the consequences of its rules. A replayable certificate records the evidence and result. A physical measurement, independently calibrated and evaluated against rival predictions, addresses whether the model describes nature. None of these layers is interchangeable.

## First experiment: a final state conceals the history

In [IEL — Information–Entropy Ledger](https://github.com/Parveen117/IEL-Information-Entropy-Ledger), the implemented synthetic state is (I, E, theta). I is held invariant; E increases by 1 + integer-square-root of the absolute effect; theta advances by one. E is a defined ledger quantity, not measured thermodynamic entropy.

Run this dependency-free Python 3.12 example from a fresh checkout:

```sh
git clone https://github.com/Parveen117/IEL-Information-Entropy-Ledger.git
cd IEL-Information-Entropy-Ledger
git rev-parse HEAD
python3.12 -B relational_science_demo.py
python3.12 -B relational_science_demo.py --verify relational_science_demo_result.json
```

| Evidence | History A | History B |
| --- | --- | --- |
| Starting state (I,E,theta) | (42,0,0) | (42,0,0) |
| Declared event effect | 123 | 124 |
| Final state | (42,12,1) | (42,12,1) |
| Exact local replay | PASS | PASS |
| Transition and entry commitments | Different | Different |

The same final state does not identify the original event. Both valid histories replay; editing A's effect to 124 without updating the original commitment fails verification. B is a legitimate alternate history, not an invalid record. If a trusted earlier head was independently retained, B does not match it. The demonstration does **not** authenticate the event, the timestamp or an externally published checkpoint, and a fully rewritten local ledger could be internally consistent.

[Source and result](https://github.com/Parveen117/IEL-Information-Entropy-Ledger/blob/a58fb09bb07cd12552864bb65b62baac616a16c5/relational_science_demo.py) · [Expected replay JSON](https://github.com/Parveen117/IEL-Information-Entropy-Ledger/blob/a58fb09bb07cd12552864bb65b62baac616a16c5/relational_science_demo_result.json).

**Practical application:** an acceptable final cold-chain temperature alone cannot distinguish an uninterrupted cold shipment from one that warmed and cooled again. A retained, authenticated sequence of sensor readings can reveal the excursion. IEL checks the supplied record's consistency; a calibrated independent sensor and secure capture are needed to establish the physical event. Similar issues arise in power-grid warnings, data provenance, scientific experiment histories and AI answers based on incomplete evidence.

## The validation architecture

```text
Question / target  ->  Declare assumptions and compatible alternatives
                   ->  Identify observations and separating tests
                   ->  Execute calculation / proof / measurement adapter
                   ->  Verify result and retain evidence / revision / history
                   ->  Reproduce; challenge with alternative or physical data
```

| Layer | Question being answered | Example |
| --- | --- | --- |
| Formal mathematics | Does a stated conclusion follow under its hypotheses? | Exact derivations or proof-checking; a finite test suite alone does not establish an unrestricted theorem. |
| Executable model | Can a reader recompute the claimed result and failure cases? | Python certificates, exact arithmetic and controlled simulation. |
| Model adequacy | Can competing models explain the same observations? Which probe separates them? | Recognition Completion and the native quantum model collision. |
| Evidence continuity | Can the supplied history be independently replayed, and can an anchored change be detected? | IEL local hash-linked transitions and replay. |
| External test | Does the specified independently calibrated experiment discriminate the models? | Thermodynamics falsification protocols; previously collected water-data campaign. |

Programming-language execution is valuable because the reader need not accept an authorial assertion to reproduce a calculation. The correctness of the implementation and the correspondence between mathematical statement and code still matter. A finite enumeration can settle a finite claim; universal mathematics needs a justified proof. Hashes establish correspondence to bytes, not truth. Measured science requires suitable observations. Formal proof assistants, version control, provenance systems and established computational reproducibility provide related foundations; the proposed contribution here is their target-aware relational integration, not historical priority.

## Where can this be used?

| Domain and concrete question | What to run or inspect |
| --- | --- |
| AI reliability: is a question's premise supported, disputed or missing evidence? | [Relational Intelligence](applications/external_benchmarks/RELATIONAL_INTELLIGENCE.md) and [runnable question demonstration](applications/external_benchmarks/relational_intelligence_demo.py). Check both structured benchmark results and raw-language failures. |
| Computing: is the output determined by the observations, or are additional readings necessary? | [Recognition Completion](applications/external_benchmarks/RECOGNITION_COMPLETION.md) and [Relational Computing](applications/external_benchmarks/RELATIONAL_COMPUTING.md), including conventional comparator results. |
| Quantum: can models with identical initial expectation signatures be discriminated by an extra observation? | [Model adequacy witness and simulation](applications/external_benchmarks/MODEL_ADEQUACY.md). Native ideal expectations distinguish GHZ+ from product-plus using the endpoint ZZ probe; this is not a physical quantum processor. |
| Thermodynamics: can independently calibrated data distinguish curvature-only coupling from cut-sensitive coupling? | [Latest NTO research in Publications](https://github.com/Parveen117/Publications/blob/main/README.md). Inspect the 10,306 exact finite controls and prospective falsifiers; do not confuse them with 10,306 physical experiments. |
| Language: can rules and scopes determine valid readings while preserving ambiguity? | [Pāṇini completion records](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/main/research/panini_grammar/COMPLETION_MAP.md) and AI benchmark results. Separate corpus and semantic work, supplied parses and independent source verification. |
| Real-world operations: can a decision be traced to observations and invalid records refused? | [Global application cases](GLOBAL_APPLICATIONS.md), [observed-data benchmarks](applications/external_benchmarks/README.md), and [Recognition Operations](applications/recognition_ops/README.md). These prototypes and retrospective tests do not establish field deployment. |

For example, the structured quantum experiment reduced materially off-model false admissions from 3,623 to 1 in 4,096 simulated trials through independent confirmation. A conventional matched gate also admitted one, the confirmation gate consumed more copies and fewer in-family cases were accepted. This is evidence for the usefulness of a model-validation step, not a unique algorithmic advantage. The latest results index retains the adverse comparisons too.

## A reusable claim-and-evidence contract

For a new research result or application, record:

1. The target claim, input type, assumptions and considered alternative models.
2. The actual data or formal premises, their provenance, and the exact code revision.
3. The declared verification method, output, cost, acceptance/abstention conditions and limits.
4. At least one test designed to reject a wrong claim or record, and a meaningful conventional comparator.
5. A replayable artifact whose digest can be checked against a trusted copy.
6. For a physical claim: a separate independent measurement protocol, calibration, uncertainties, prospective criteria and failure outcome.

Some existing examples implement subsets of this contract; it is the organising research direction, not yet a single universal end-to-end certification service. It does not claim that a program's successful self-test establishes every assumption or guarantees scientific correctness.

## For new cloners — human researchers and AI reviewers

Start with this guide, run the IEL experiment, then run a relevant domain verifier. Make clear what you actually executed. Read the exact mathematical hypotheses or measurement contract and the source revision; inspect the negative and alternative results. Assess whether the same target, evidence and verification semantics are preserved across domains rather than assuming a shared vocabulary proves the bridge.

The goal is to make scientific work **inspectable, executable, comparable and challengeable**. A reader can test a precise claim and its limitations rather than simply accept or dismiss a broad philosophical statement.

Next: [today's verified and falsifiable results](LATEST_VERIFIED_RESULTS.md) · [all public repositories with clone commands](PUBLIC_REPOSITORY_MAP.md) · [AI review guide](AI_RESEARCH_GUIDE.md).
