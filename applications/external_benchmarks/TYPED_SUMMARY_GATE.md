# When a summary puts a correct number on the wrong claim

A source says the east port stored **12 crates** and the west office logged
**9 letters**. Exchange the numbers between sentences. Both numbers and
every content word still appear in the source. The existing detector clears
the swapped answer. The [new review check](typed_summary_gate.py) finds two
missing local numeric witnesses and requests review.

## Framework citation and implementation

- [MR-01, Typed Residue Non-Cancellation, Theorem 3.1 and Corollary 3.2](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/morphic_recognition/01_typed_residue_non_cancellation.md#3-typed-residue-non-cancellation-theorem)
  supplies the admission rule. In the integer direct sum with five coordinates,
  retain upstream review, empty input, missing lexical anchor, missing local
  number and missing local polarity. The vector is zero exactly when all
  five coordinates vanish. This preserves every upstream review decision.
  Section 6 also explains why a positive norm has the same zero set.
- [Recognition Residue Calculus reading guide](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/RECOGNITION_RESIDUE_CALCULUS.md)
  locates this theorem within the framework. The theorem justifies how
  obligations combine. The choice of linguistic obligations is experimental.
- [Existing RAGTruth adapter](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/applications/external_benchmarks/ai_ragtruth.py)
  supplies the original prompt, evaluation engine and cohort conventions.
  The [pinned RNKE engine](https://github.com/Parveen117/Artificial-intelligence/blob/454f3b19725b61f17d1ad8489a6491939f5f673f/ai_trust_enablement/ai_hallucination_recognition_engine.py)
  remains unchanged. The new check is an offline postprocessor.

For each answer sentence require at least one nonempty lexical anchor set,
at least half of its distinct anchors in a source sentence, all its numeric
tokens there, and matching presence of a listed negation token **in that same
sentence**. Record the first failing stage per sentence or the first complete
witness index. Only the source can supply this witness. The detector still
receives its original prompt. An empty source or answer blocks clearance.

## Retrospective result on model-generated summaries

The [RAGTruth archive](https://github.com/ParticleMedia/RAGTruth/tree/c103204b9ce28d6bbad859304bf30de72b8ed8fe/dataset)
contributes 900 good-quality Summary test responses across 150 sources. A
positive response has at least one annotated span other than implicit-true.
There are 196 positives. Labels enter scoring and cohort integrity checks only.
The same test split appeared in the [earlier result](ai_result.json). No
threshold was fitted here. This is an exploratory revisit.

| Rule | Cleared | Positive among cleared | Flagged for review | Unmarked among reviewed |
| --- | ---: | ---: | ---: | ---: |
| Existing RNKE | 30 | 4 | 870 | 678 |
| RNKE plus MR-01 veto | 9 | 1 | 891 | 696 |
| Direct conventional conjunction | 9 | 1 | 891 | 696 |
| Lowest upstream residue at the same clearance count | 9 | 1 | 891 | 696 |

The veto sent three additional annotated and eighteen additional unmarked
responses to review. Clearance fell from 3.33% to 1.00%. The conventional
conjunction agreed on every decision. A separate budget-matched comparison
took the nine lowest original open residues among the 30 clearances, breaking
ties by response ID. It matched the counts. This retrospective ranking uses
the candidate's total clearance budget and needs the whole batch. The sample
provides no evidence of improved accuracy at equal coverage.

The [certificate](typed_summary_gate_result.json) records the number swap and
a negation swap that the new rule detects. It also preserves an important
failure. Both systems clear “Bob visited Alice” given “Alice visited Bob”.
Role, time, coreference, paraphrase and semantic scope require separate
evidence. The sentence splitter and English token heuristic can miss or
misclassify those distinctions. Clearance alone cannot establish truth.
The next test should hold coverage fixed on new source groups and check
an independently evaluated role extractor.

## A separate controlled repair for reversed roles

The [role control](ordered_role_control.py) supplies ordered agent, verb and
patient to the existing [kāraka-inspired four-corner evidence gate](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/applications/external_benchmarks/FOUR_CORNER_RECOGNITION.md).
In [MR-01 §4, Theorem 4.2](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/morphic_recognition/01_typed_residue_non_cancellation.md#L117-L195),
a linear aggregate is faithful only if its restricted kernel is trivial.
Here the word-set collision is a finite analogue. More directly, the
[observation-fibre criterion, *When Spectra Forget Order*, T18.1](https://github.com/Parveen117/Publications/blob/d3e4521fb76959ce2babc43e6c7ae380c031ef75/SPECTRAL%201.pdf)
requires equal observations to imply equal targets. Swapping visitor and
visited preserves the token set and changes the ordered target.

With upstream clearance stipulated, all 288 constructed active/passive pairs
pass the lexical check. The [role result](ordered_role_result.json) admits
144 matching relations and abstains on all 144 reversed relations. A direct
ordered-tuple equality check agrees. The four names, three verbs, two voices
and two orientations are enumerated exhaustively. Unrecognized templates
abstain after the lexical check. This separate control was developed after
seeing the failure and has no effect on the 900-response results. Extending
it to raw summaries still needs independently validated role extraction.

## Replay

Use Python 3.12 from this directory. Obtain the two RAGTruth JSONL files and
the original engine via the [existing acquisition instructions](README.md#reproduce).
Keep the external engine in the import path and source data outside version
control. Verify the upstream files before running third-party code.

```sh
python3.12 -B -m unittest -v test_typed_summary_gate
python3.12 -B ordered_role_control.py
python3.12 -B typed_summary_gate.py source_info.jsonl response.jsonl --verify
```

The nine local tests run without external inputs. Full replay also exercises
the actual engine on four constructed controls and every response. The local
run used GitHub slices of the pinned Summary cohort. The verifier accepts
the complete upstream files or that same cohort, checking the SHA-256 of
canonical sorted tuples of response ID, source ID, reference, answer and
binary annotation. It checks the evaluator files and recomputes the entire
result, excluding nondeterministic engine timestamps. No raw dataset or
third-party engine is redistributed.

## Citation

Cite M. Dabas, *Recognition Kernel Framework*, v3.4, [doi:10.5281/zenodo.25281563](https://doi.org/10.5281/zenodo.25281563), MR-01 §3, for the rule combining obligations. For the finite role test cite *When Spectra Forget Order*, T18.1, as recorded in the [citation guide](FRAMEWORK_APPLICATION_CITATIONS.md). Cite the RAGTruth dataset and the application revision separately when reporting the empirical counts.
