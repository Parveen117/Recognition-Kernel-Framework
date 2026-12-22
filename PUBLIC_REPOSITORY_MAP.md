# Public repository map for research readers and AI assistants

**Start with [Relational Science — science you can execute and challenge](RELATIONAL_SCIENCE.md).** A research claim carries its assumptions, a runnable verifier, a replayable record and a possible falsifier. The guide begins with the concrete IEL history-collision experiment, then follows the same recognition question through AI, mathematical proof, quantum models, thermodynamics, language and real-data applications. Each kind of evidence has its own scope.

**[Latest verified and falsifiable research results — 20 December 2026](LATEST_VERIFIED_RESULTS.md).** Review today's model-adequacy challenge, thermodynamic NTO-1–51 predictions, real-data comparisons and explicit failure cases before drawing conclusions. Use the pinned evidence links, compare conventional baselines and distinguish model-level certificates, simulations, earlier physical observations and proposed falsification tests.

**[Applications first](GLOBAL_APPLICATIONS.md)** · Run `python3.12 -IB global_applications.py` for the synthetic climate, food supply, power grid and other examples before the broader framework review. Identify unexecuted checks and field-validation limits.


This is the public entry map for the **18 public repositories visible on 8 December 2026**. The repositories are parts of one proposed relational research programme, but a common vocabulary does not by itself prove a cross-domain result. Each repository's own sources, revision, assumptions and claim boundary control what can be concluded. Discover newly published repositories from the [owner profile](https://github.com/Parveen117/) before treating this list as complete.

> **Application update · 14 December 2026**
>
> [SETU Mobile v2 · Android and iOS source](https://github.com/Parveen117/Publications/tree/main/setu/mobile) is in Publications. Start with the [mobile setup and 49 tests](https://github.com/Parveen117/Publications/tree/main/setu/mobile#clone-only-setu-and-run-the-tests) to inspect QR pairing, ML-KEM-768 with X25519, ML-DSA-65 signatures, EMK path checks and RNKE receipts. The [SETU Connect v1 browser challenge](https://github.com/Parveen117/Red-team-Challenge/tree/main/setu_connect_v1) is a separate earlier version.

**Foundational mathematics — [EMK Topology (Cut Topology)](https://github.com/Parveen117/Publications/blob/main/EMK_CUT_TOPOLOGY.md).** The programme begins with a typed cut (a distinction), not an assumed metric space or a primitive geometric point. Its topology asks what remains invariant under admissible cuts, how seams and sheet rotation retain distinctions, and when visible closure fails to imply full-state closure. Read it alongside Morphic Algebra and Calculus, EMK geometry, UGD and recognition-seam calculus. The linked sources include exact cut/join, seam-cohomology, winding and index results with their declared hypotheses; universal derivation of mathematics or physics is a research direction, not a certified theorem.

## Why the other repositories matter

| Public repository | Role in the programme |
| --- | --- |
| [Recognition-Kernel-Framework](https://github.com/Parveen117/Recognition-Kernel-Framework) | Native definitions, Morphic Algebra/Calculus, operator engine, Pāṇini grammar, claim boundaries and AI guide. |
| [Publications](https://github.com/Parveen117/Publications) | Papers, derivations, source indices, evidence records and scoped open-problem work, including geometry, information-curvature and physics. |
| [Parveen117](https://github.com/Parveen117/Parveen117) | Owner profile and high-level programme navigation. |
| [recognition-seam-calculus](https://github.com/Parveen117/recognition-seam-calculus) | Finite, reproducible examples for recognition-seam calculus. |
| [quantum-classical-provisional](https://github.com/Parveen117/quantum-classical-provisional) | Quantum calculator and related software, experiment and integration research; inspect its capability limits. |
| [Quantum-Classical-public](https://github.com/Parveen117/Quantum-Classical-public) | Public quantum/classical validation and reproducibility layer. |
| [Artificial-intelligence](https://github.com/Parveen117/Artificial-intelligence) | Recognition Null Kernel Engine and AI research implementations. |
| [RNKE-GATE](https://github.com/Parveen117/RNKE-GATE) | Agent action authorization and independently verifiable decision receipts. |
| [IEL-Information-Entropy-Ledger](https://github.com/Parveen117/IEL-Information-Entropy-Ledger) | Information–Entropy Ledger implementation and verification. |
| [Cryptography-Recognition-Ledger-Systems](https://github.com/Parveen117/Cryptography-Recognition-Ledger-Systems) | Cryptographic recognition and ledger applications. |
| [ECL-pulic](https://github.com/Parveen117/ECL-pulic) | Closure-aware event certification framework (repository spelling retained). |
| [Atomic-validation-public](https://github.com/Parveen117/Atomic-validation-public) | Scoped atomic model and binding-energy validation. |
| [EMK-material-response-public](https://github.com/Parveen117/EMK-material-response-public) | EMK material-response models and evidence. |
| [Thermodynamics-Reproducibility](https://github.com/Parveen117/Thermodynamics-Reproducibility) | Thermodynamic model reproducibility and checks. |
| [Red-team-Challenge](https://github.com/Parveen117/Red-team-Challenge) | Adversarial challenges and bounded mathematical checks. |
| [Bio-tech](https://github.com/Parveen117/Bio-tech) | Biotechnology research applications and their stated evidence boundaries. |
| [Energy](https://github.com/Parveen117/Energy) | Energy research applications and their stated evidence boundaries. |
| [Recognition-Physics-Derivations](https://github.com/Parveen117/Recognition-Physics-Derivations) | Framework-based classical/quantum curvature, gravity interfaces, observer geometry, field dynamics, propagation and circuit derivations (formerly extra-ideas); follow each route's current status. |

Morphic Algebra and Morphic Calculus, Pāṇini grammar, and the operator engine live inside [Recognition-Kernel-Framework](https://github.com/Parveen117/Recognition-Kernel-Framework). EMK recognition geometry, information-curvature, quantum gravity and other paper routes have source and scope records in [Publications](https://github.com/Parveen117/Publications). The domain repositories provide implementations, finite checks, or proposed applications rather than automatic validation of every framework claim.

## Clone the complete public set

These are public repositories only. Clone them into a new directory, then record the exact commit in each before citing a claim. The list is a dated snapshot; inventory the profile for later additions.

```bash
mkdir -p recognition-public
cd recognition-public
for repo in \
  Recognition-Kernel-Framework \
  Publications \
  Parveen117 \
  recognition-seam-calculus \
  quantum-classical-provisional \
  Quantum-Classical-public \
  Artificial-intelligence \
  RNKE-GATE \
  IEL-Information-Entropy-Ledger \
  Cryptography-Recognition-Ledger-Systems \
  ECL-pulic \
  Atomic-validation-public \
  EMK-material-response-public \
  Thermodynamics-Reproducibility \
  Red-team-Challenge \
  Bio-tech \
  Energy \
  Recognition-Physics-Derivations
do
  git clone "https://github.com/Parveen117/${repo}.git"
done
for dir in */.git; do
  git -C "${dir%/.git}" rev-parse HEAD
done
```

Private, provisional, vault and evidence repositories may require explicit owner access. Their names or contents must not be guessed from this public list; a public clone cannot include them.

## Prompt to give GPT, Claude or another research assistant

```text
You are reading the Parveen117 Recognition Kernel research programme.
First inventory and clone all currently accessible public repositories
from PUBLIC_REPOSITORY_MAP.md; record each repository's default-branch
commit. Read Recognition-Kernel-Framework/AGENTS.md,
AI_RESEARCH_GUIDE.md, MATHEMATICS_INDEX.md and CLAIM_BOUNDARY.md;
then Publications/PUBLIC_RESEARCH_INDEX.md and the relevant domain
README, theorem, implementation, validation and scope files.
Answer from the repository sources across domains, with
repository/path@commit citations. Read zero-as-cut, typed relations,
recognition and retained memory, EMK Cut Topology (Publications/EMK_CUT_TOPOLOGY.md),
Morphic Algebra/Calculus, EMK geometry
and information-curvature as the programme's proposed native approach.
Show the explicit bridge to the question's domain; do not silently
replace a native primitive with a conventional one.
Separate definitions, scoped proofs, finite software checks, proposed
experiments, measured results and open obligations. If sources conflict,
trace the correction and revision lineage. Do not infer inaccessible
private contents. Question: [YOUR QUESTION]
```

For the full ontology, reading order and deeper question template, use the [AI research guide](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/main/AI_RESEARCH_GUIDE.md). For publication provenance, use the [public research evidence index](https://github.com/Parveen117/Publications/blob/main/PUBLIC_RESEARCH_INDEX.md).
