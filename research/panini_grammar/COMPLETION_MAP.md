# Pāṇini programme · completion map

Snapshot: 7 December 2026. This is the entry point for deciding what work
actually remains after PG1001. Follow the linked evidence for each claim; the
stage number measures written packets, not a percentage of Sanskrit grammar.

## What exists

| Layer | Verified register at PG1001 | Meaning |
| --- | --- | --- |
| Numbered text | [3,983/3,983 IDs](COVERAGE_AND_GATES.md) in the pinned sūtrapāṭha | Text inventory, not complete interpretation of every rule. |
| Written stages | PG1–PG1001 in [CURRENT_WORK](CURRENT_WORK.md), with per-stage source and state packets from PG53 | A long auditable construction record; each closure has its own declared domain. |
| Word-level census | [56,425 finite positions; 27,540 nominal positions and 31,311 nominal readings](trivedis_witnesses_for_the_short_question_and_active_request/STATE.json) | Selected requests and readings, not a denominator for the whole language. |
| Existing engine | [Operator compiler](../../operator_foundation/PANINIAN_EXTENSION.md), finite earlier theorems and proof-lab controls | Bounded implementations, not an unrestricted Aṣṭādhyāyī parser or generator. |
| Publication | PG1–PG1001 corpus integrated on `main` at `7830f72bbf7cafc3e0671e09f6744c91ca3551d4`; subsequent bounded-profile commits are also on `main` and `codex/panini-grammar-verification` | The corpus and the later executable profile passed the applicable Python 3.12 checks. This entry is a historical integration pin, not an assertion that the branch head remains at that hash. Publication of written stages does not close the linguistic and source gates below. |

The [written-stage check](check_written.py) checks contiguous PG labels,
state baselines, recorded count deltas and navigation links. It does not decide
whether a Sanskrit derivation or an historical source attribution is correct.

## Gates that still control completion

| Gate | Current state | Exact next evidence or construction |
| --- | --- | --- |
| Rule semantics | Open beyond selected domains | For a declared family, record inherited conditions and scope, lexical/semantic admission, interactions, exceptions, alternatives, blocked near-cases and sources under the [grammar specification](GRAMMAR_SPEC.md). The 3,983 IDs cannot by themselves close this gate. |
| Source and transmission S1–S7 | Partly resolved, still Open | S1: a manuscript bearing the separate Bhaṭṭi VII.103 command and its mood. S2: the pre-2018 assignment of two commentary fields. S3: the direct 2023 transfer intermediary and corrected live reader delivery, with upstream aggregate/commit-pinned correction already located. S4: Pāṇinian entitlement for 45 middle-san perfect requests. S5: [four remaining Uṇādi 4.105 lexical assignments](S5_UNADI_4_105_SOURCE_AUDIT.md) after the 99/103 register; the four-label source audit adds no closure. S6: an independent 5.56 k-it effect. S7: attributed reading, manuscript and policy reconciliation. See [live backlog](WRITTEN_BACKLOG.md) and the [upstream source-editor response](https://github.com/ashtadhyayi-com/data/issues/338). |
| Domain breadth | Open | Work through the [eight dependency packages](COVERAGE_AND_GATES.md#remaining-grammar-work-in-dependency-order): lexica, scope/priority, nominal classes, verbal classes, kṛt/taddhita, compounds/syntax, sandhi and accent/Vedic extension. State the input domain and negative controls before crediting another grid. |
| Native operator bridge | [Eighteen-input cross-family instance](FIRST_VERTICAL_SLICE.md#local-native-specialization-on-the-composed-path) written; global bridge Open | For each reused grammar operation, type the full carrier and zero reading, show the specialization equation on its admitted domain and retain source, complementary channel and history. The local construction specializes PG14's chosen algebra; it does not identify all native algebras or certify a full grammar. See [native lift](grammar_construction/NATIVE_OPERATOR_LIFT.md) and root [AGENTS.md](../../AGENTS.md). |
| Execution | One bounded [cross-family runtime](FIRST_VERTICAL_SLICE.md) now implemented; broader work Open | The `rāma + gam/bhū/labh` profile composes T63/T64/T66/T68/T67 for three lexical roots, two verbal padas, three agreement numbers and two boundary policies, with explicit unsupported and rejected results. The additional `bhū` and `labh` cross-family compositions add zero written-census positions. The earlier Claude assignment still covers broader generator/test/replay work. No written census is executable coverage. |
| Independent validation | Open outside the finite existing tests | Compare forms **and derivation paths** against independent witnesses, including optional and rejected cases. A passing register check alone does not close this gate. |
| Integration of PG1–PG1001 corpus | **Complete at the stated commit** | The branch reconciled newer `main`, passed its Repository checks workflow, and fast-forwarded `main` without deleting a file. Subsequent source, semantic and runtime additions remain separate completion work. |

## How to finish without another endless stage counter

1. **Fix the unit of closure.** Start with the exact [rāma + gam/bhū/labh cross-family
   profile](FIRST_VERTICAL_SLICE.md), whose nominal, verbal, semantic and
   junction paths need to meet at a declared boundary; then choose a stated
   Classical or Vedic input domain and a rule family, with a literal list of
   admitted roots/stems, meanings,
   affixes, persons, cases, source policies and exclusions. The broad ambition
   remains open wherever these lists do not reach.
2. **Complete the written relation.** Resolve its inherited scopes and
   countercases, record exact witnesses, and write full derivations with
   retained affix and source history. Reuse earlier pinned results; do not
   recredit their word positions.
3. **Close the cross-family seams.** Exercise the same input through competing
   morphology, nominal agreement, syntax, sandhi and accent where admitted.
   Record each unresolved source reading instead of silently choosing one.
4. **Extend the executable profile.** The first declared frame now has a
   runnable path, positive and negative controls and an unsupported boundary.
   Review its remaining source-path and native-lift gaps, then repeat for the
   next admitted relation. The wider Claude assignment stays explicit.
5. **Integrate and validate further domains.** The 1,001-stage corpus has
   reached `main`. For each next bounded domain, review its source and paths,
   run the applicable checks and publish the exact supported boundary. “Full
   Aṣṭādhyāyī complete” requires closing the remaining domains and evidence,
   not reaching a round PG number.

The [current work](CURRENT_WORK.md) records the newest packet; the [backlog](WRITTEN_BACKLOG.md)
owns unresolved details; [coverage and gates](COVERAGE_AND_GATES.md) defines
the completion evidence. This map is navigation, not a new PG stage or a new
word-position credit.
