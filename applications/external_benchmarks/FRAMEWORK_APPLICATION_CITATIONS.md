# Citing the theory behind the applications

Each row names a specific mathematical input and the experiment that uses it.
For a paper or independent replication, cite the relevant theorem **and** the
application code and result at the version examined. [Download the two source
citations in BibTeX](framework_sources.bib). The source releases predate the new
benchmarks. Their DOIs identify the collections containing the theory.

## From a claim to its evidence

| Application and result | Framework source | What the source supplies | What the experiment adds |
| --- | --- | --- | --- |
| [Forecasting with complementary history](global_challenge_pilots/MEMORY_LEARNING.md) · [replay](global_challenge_pilots/memory_learning_certificate.json) | [MR-02, Thms 4.1 and 6.1](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md#L110-L320) | When a linear target can be recovered from an endpoint, and the minimum additional information when it cannot | One retained difference reconstructs two linear weekly predictions. Four historical comparisons assess the performance of the expanded forecast bank. Rainfall counts and the median correction are empirical choices. |
| [Summary evidence check](TYPED_SUMMARY_GATE.md) · [replay](typed_summary_gate_result.json) | [MR-01, Thm 3.1 and Cor. 3.2](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/morphic_recognition/01_typed_residue_non_cancellation.md#L61-L116) | Every mandatory residual must vanish for closure | The rule requires a single supporting sentence for anchors, numbers and polarity. On 900 RAGTruth responses it sends three more annotated and 18 more unmarked answers to review. |
| [Controlled role reversal](ordered_role_control.py) · [replay](ordered_role_result.json) | [When Spectra Forget Order, T18.1](https://github.com/Parveen117/Publications/blob/d3e4521fb76959ce2babc43e6c7ae380c031ef75/SPECTRAL%201.pdf) · [role-sensitive four-corner recognition](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/applications/external_benchmarks/FOUR_CORNER_RECOGNITION.md) | Equal readouts must imply equal targets to justify a decoder. A word set can lose who acted on whom. | The ordered frame admits 144 matching and abstains on 144 reversed controlled pairs. The four-name grammar is separate from the raw summary evaluation. |
| [Bell-pair gate-order test](https://github.com/Parveen117/quantum-classical-provisional/blob/8485327899347712479bf559df2d856e449d37d7/native_relational_qc/BELL_MEMORY.md) · [replay](https://github.com/Parveen117/quantum-classical-provisional/blob/8485327899347712479bf559df2d856e449d37d7/native_relational_qc/bell_memory_certificate.json) | [When Spectra Forget Order, T5.1, T5.4 and T18.1](https://github.com/Parveen117/Publications/blob/d3e4521fb76959ce2babc43e6c7ae380c031ef75/SPECTRAL%201.pdf) · [source audit](https://github.com/Parveen117/Publications/blob/d3e4521fb76959ce2babc43e6c7ae380c031ef75/papers/nonlinear-spectral-blindness/SOURCE_AUDIT.md#L7-L14) | Reversal can leave spectra unchanged. A sufficient measurement set separates each target pair. | The calculator shows that XZ distinguishes H then S from S then H when local readouts and ZZ agree. Within 24 promised Clifford actions, six fixed or at most five adaptive Pauli settings suffice. |
| [Complementary channel and future readout](https://github.com/Parveen117/quantum-classical-provisional/blob/8485327899347712479bf559df2d856e449d37d7/native_relational_qc/BELL_MEMORY.md#where-the-framework-enters) · [earlier one-qubit application](global_challenge_pilots/DISCOVERED_FOUNDATIONS_APPLICATIONS.md) | [RSC, Thm 5.1](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/24_clock_free_recognition_seam_cut_calculus.md#L185-L261) · [MR-04, Thms 1 and 3](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/morphic_recognition/04_future_complete_linear_recognition.md#L68-L241) | Composition includes the intermediate complementary channel. The future observation span gives the minimum linear state dimension. | Under independent local Clifford continuations the full correlation carrier needs all nine real coordinates to retain every future ZZ readout. The calculator checks 216 future readouts. This is a different target from identifying a member of the finite 24-action family. |

## Sources for citation

1. M. Dabas (2026), *Recognition Kernel Framework: Mathematical Proof-Transport
   Certificate Cartridge*, v3.4, [Zenodo, 10.5281/zenodo.25281563](https://doi.org/10.5281/zenodo.25281563).
   Name the cited theorem and the chapter, *Typed Residue Non-Cancellation*,
   *Path Blindness and Minimal Memory Repair*, *Future-Complete Linear Recognition*
   or *Clock-Free Recognition-Seam Cut Calculus*. The four linked texts match
   the [archived source revision](https://github.com/Parveen117/Recognition-Kernel-Framework/tree/486bd638b580a5598576611fef66b2c890680bab).
   See [release provenance](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/RESEARCH_PROVENANCE.md).
2. M. Dabas (2026), *When Spectra Forget Order*, in the Publications v3.3
   collection, [Zenodo, 10.5281/zenodo.22164767](https://doi.org/10.5281/zenodo.22164767).
   The [release copy](https://github.com/Parveen117/Publications/blob/75aeb2cb941e8e85dcd29bd912c8a24f1ef9fa5f/SPECTRAL%201.pdf)
   and the paper linked above share Git blob `d4a622161988b94a1b522a579efdb47830e16bec`.
   See [collection provenance](https://github.com/Parveen117/Publications/blob/d3e4521fb76959ce2babc43e6c7ae380c031ef75/RESEARCH_PROVENANCE.md).
3. For the application results use the study title, repository and tested commit,
   including the [quantum calculator revision](https://github.com/Parveen117/quantum-classical-provisional/commit/8485327899347712479bf559df2d856e449d37d7).
   Include the data source from the [forecast protocol](global_challenge_pilots/memory_protocol.json)
   or [RAGTruth study](TYPED_SUMMARY_GATE.md) when using their records.
   The [RRC guide](../../RECOGNITION_RESIDUE_CALCULUS.md) and [EMK Cut Topology](https://github.com/Parveen117/Publications/blob/d3e4521fb76959ce2babc43e6c7ae380c031ef75/EMK_CUT_TOPOLOGY.md)
   explain the wider research programme. The specific theorems above are the
   references for the mathematical claims.

The conventional equivalents agree with the implementations at matched inputs
in these tests. Historical performance, synthetic controls and ideal quantum
calculations each address different questions. No hardware run, production
release or independent field trial accompanies this update.
