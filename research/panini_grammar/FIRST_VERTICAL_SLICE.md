# First cross-family profile · rāma with gam, bhū or labh across three numbers

7 December 2026 · First bounded runtime profile after PG1001. This is **not**
PG1002, a new word-position credit, an unrestricted generator, or a claim that
the full grammar is complete. It names one sourced input on which four
previously separate layers must agree. The [runtime](vertical_slice.py) now
composes their existing engines for singular, dual and plural agent frames
with the three selected roots `gam`, `bhū` and `labh`;
the wider implementation work
and source backlog retain their separate owners and gates.

## Admitted input and readouts

| Field | Admitted value |
| --- | --- |
| Language and task | Classical Sanskrit, **generation** from a supplied semantic frame; unaccented prose, not unrestricted sentence analysis |
| Lexical inputs | The masculine a-stem `rāma`; `gam/motion` and `bhū/being` with the selected bhvādi parasmaipada of [T64](../../theorum/64_ting_lat_parasmaipada_theorem.md), or `labh/obtain` with the selected ātmanepada of [T66](../../theorum/66_lat_atmanepada_theorem.md) |
| Event | An explicit agent `rāma` in singular, dual or plural; matching ordinary kartari present `laṭ` and third person (`prathama`); no overt object, destination, preverb or derived stem. For `labh`, the attainable theme is left implicit in discourse; this profile does not validate valency or infer an object. |
| Boundaries | Nominal `rāma + su`, verbal `gam/bhū/labh + śap + tiṅ`, then a **pada** boundary; the joined readout declares saṃhitā before selected initial `g`, `bh` or `l`; a separate readout declares avasāna after the nominal |
| Expected outputs | See the exact eighteen readouts below. Avasāna and saṃhitā are different boundary policies, not competing readings of one fully specified input. |

| Root | Agent number | Nominal at avasāna | Finite form | Joined saṃhitā sentence |
| --- | --- | --- | --- | --- |
| `gam` | Singular | `rāmaḥ` | `gacchati` | **`rāmo gacchati`** |
| `gam` | Dual | `rāmau` | `gacchataḥ` | **`rāmau gacchataḥ`** |
| `gam` | Plural | `rāmāḥ` | `gacchanti` | **`rāmā gacchanti`** |
| `bhū` | Singular | `rāmaḥ` | `bhavati` | **`rāmo bhavati`** |
| `bhū` | Dual | `rāmau` | `bhavataḥ` | **`rāmau bhavataḥ`** |
| `bhū` | Plural | `rāmāḥ` | `bhavanti` | **`rāmā bhavanti`** |
| `labh` | Singular | `rāmaḥ` | `labhate` | **`rāmo labhate`** |
| `labh` | Dual | `rāmau` | `labhete` | **`rāmau labhete`** |
| `labh` | Plural | `rāmāḥ` | `labhante` | **`rāmā labhante`** |

The output is **not** a lookup from `rāmaḥ + gacchati` to another string.
Preserve the `su` identity, its markers and underlying pada-final s/ru history
until the following boundary is known. A surface-only projection to the
pause form loses the evidence needed by the joined rule. [PG1's grammar
contract](GRAMMAR_SPEC.md) already distinguishes underlying morpheme, surface,
boundary and rule-relative visibility.

## Source-annotated path

1. The supplied semantic frame says Rāma is the agent. Kartari `tiṅ`
   expresses the agent in the [T68 abhihita ledger](../../theorum/68_karaka_vibhakti_carrier_theorem.md).
   For an **overt** agent nominal, select nominative under the stated
   2.3.46 policy. This is a declared semantic input, not an inference from a
   previously printed noun. The separate implicit-agent/no-pada case in T68
   does not license deleting an explicitly requested Rāma.
2. [T63](../../theorum/63_sup_vibhakti_resolver_ladder_theorem.md) already
   supplies the selected masculine a-stem nominative singular with `su` and
   its avasāna output `rāmaḥ`. [T64](../../theorum/64_ting_lat_parasmaipada_theorem.md)
   supplies `gacchati` under the selected `gam`, śap, `tip` construction.
   Reuse those exact constructions; do not count either form again.
3. In singular saṃhitā, preserve the nominal's source-final `s` rather than freezing
   its pause visarga. The rule-specific dependency is `s` → `ru` under
   **8.2.66**, `ru` → `u` before the voiced `g` under **6.1.114**, and `a+u`
   → `o` under **6.1.87**. This gives `rāmo gacchati`. [T67](../../theorum/67_pada_to_line_external_sandhi_theorem.md)
   provides this kind of pre-pause pada-to-line interface on its own named
   Vedic examples, not a prior certificate for this new Classical sentence.
   The [Kāśikā and Siddhāntakaumudī at 6.1.114](https://ashtadhyayi.com/sutraani/6/1/114)
   establish the inherited conditions; the [8.2.66 source note](https://ashtadhyayi.com/sutraani/8/2/66)
   displays the exact `rāma + su + gacchati` path. Kielhorn's [printed
   grammar, §35(a)](https://upload.wikimedia.org/wikipedia/commons/e/e0/A_grammar_of_the_Sanskrit_language_%28IA_grammarofsanskri00kiel%29.pdf#page=31)
   independently prints the joined result.
4. The dual nominative `rāmau` and finite `gacchataḥ` require no external
   change before the following `g`. For plural, T63's nominative gives
   pre-pause `rāmās`; 8.2.66 produces `rāmāru`, **8.3.17** changes `ru` to
   `y` before the admitted voiced `g`, and **8.3.22** deletes that `y` after
   `ā` before a consonant. This yields `rāmā gacchanti`. The
   [8.3.17 commentary](https://ashtadhyayi.com/sutraani/8/3/17) and
   [8.3.22 commentary](https://ashtadhyayi.com/sutraani/8/3/22) print the
   corresponding `deva` a-stem path. A [Sanskrit Bhāratī teaching table](https://saakalyam.org/media/downloads/sbpr/class1.pdf#page=77)
   separately records the three Rāma nominatives and agreeing gam forms;
   the joined plural is also [printed explicitly](https://oursanskrit.com/2017/02/05/lesson-6/).
5. In the second frame T64 derives `bhavati`, `bhavataḥ`, `bhavanti`
   through the distinct `bhū` + śap verbal history. The `bh` onset is a
   member of the soft consonants admitted by [6.1.114's inherited haś
   condition](https://sanskritdocuments.org/~sanskrit/learning_tools/ashtadhyayi/vyakhya/6/6.1.114.htm);
   it has the same `ru → u → o` singular junction, not the same verbal
   derivation. In plural `bh` admits the `ru → y → ∅` path described by
   [8.3.17](https://ashtadhyayi.com/sutraani/8/3/17) and
   [8.3.22](https://ashtadhyayi.com/sutraani/8/3/22), yielding
   `rāmā bhavanti`. Dr. Vamshi Krishna Ghanapaathi's [independent noun and
   verb tables](https://vedavishtaram.in/sanskrit/s050_word_types.html)
   list the three isolated Rāma and bhū forms, including `bhū` in the
   being sense. An [external sandhi teaching grid](https://www.scribd.com/document/994554942/ESG-2A-Aug2020)
   separately prints the exact singular and plural joined pairs; its
   digitized text has OCR damage, so the commentarial rules and isolated
   tables are retained as separate controls. The dual is a composition
   inference from the independent isolated forms and unchanged `rāmau`
   junction, not an independently attested sentence here.
6. The third frame switches the verbal **pada** and entire ending history.
   [T66](../../theorum/66_lat_atmanepada_theorem.md) derives `labhate`,
   `labhete`, `labhante` under ātmanepada. Its third-dual path retains
   `3.4.79 → 3.4.113 → 7.2.81 → 6.1.66 → 6.1.87`, a different internal route from
   the parasmaipada verbs; T66's first-singular antaraṅga discrepancy does
   not belong to these three third-person requests. The [Central Sanskrit
   University's printed lesson](https://sanskrit.nic.in/msp/upload/digitized_slm_pdf/Prak_Shastri/1st_year/PS_I_01_P2_Path_1_6.pdf#page=42)
   independently lists all three `labh` forms as ātmanepada. A [sandhi
   handbook](https://arshakulam.org/wp-content/uploads/2015/10/sandhihandbook.pdf#page=11)
   explicitly works the short-`aḥ` + `labhate` `l`-onset as `-o labhate`.
   The Rāma subject and all three full joined strings here are **bounded
   compositions**, not quotations of those exact sentences. The same
   long-`ā` plural route is locally guarded to this `l` onset. The
   attainable theme is discourse-implicit; no object deletion rule or
   general valency theory is being introduced.

The `8.2.66` prerequisite comes from the Tripādī while `6.1.114` is in the
earlier section. The source explicitly treats the dependent `ru` as available
to this operation; a global rule that simply prohibits all such access would
lose this example. Conversely, do not infer unrestricted Tripādī visibility
from this one dependency. T63/T64's finite resolver ladder was qualified by
[PG1](COVERAGE_AND_GATES.md); its broad domain-containment rhetoric is not a
general priority algorithm for the 3,983 sūtras.

## Exact handoff and refusal cases

| Request | Required result | Why this matters |
| --- | --- | --- |
| The declared agent, selected `gam`, `bhū` or `labh` and **saṃhitā** frame in each number | The nine joined outputs above, with separately owned nominal, verbal, kāraka and junction events | Accepted paths, including zero junction events in the dual and three different events in the singular/plural |
| The same nominal with **avasāna** after it | The matching isolated nominative above, with the finite word kept as a different requested segment | Boundary input is load-bearing; it is not a rival joined form |
| The joined input after substituting a raw literal `rāmaḥ` with no `su` or derivation history | **Unsupported input**, unless an explicit, separately sourced analysis restores its lexical and boundary history | No reverse inference from a bare surface string |
| An unlisted stem, root/sense pairing, preverb, lakāra, register or accent | **Unsupported domain**; state the missing feature | This profile says nothing about its forms |
| One supplied agent marked singular with a requested dual `tiṅ` under this strict frame | **Rejected frame** with the contradictory agreement features | A genuinely inconsistent input differs from missing lexical evidence |
| A source-qualified input with two admitted histories but one visible spelling | Keep **both licensed analyses** and their provenance, do not collapse them by output string | Branch identity is not surface equality; the present one-path profile does not supply a second history |

The runtime returns a structured status (`licensed`, `rejected` or
`unsupported`), output and source-annotated event path. `ambiguous` is reserved
for a later multi-analysis domain; this generation profile supplies one
lexical input. The path retains the exact source-final `s`, ru substitution,
boundary and selected readout even when the output surface is `rāmo`.

Run `python3.12 -m research.panini_grammar.vertical_slice` for the admitted
joined frame. A complete JSON request can be supplied with `--request FILE`;
the module exposes `DEFAULT_REQUEST` as the exact schema. Changing
`boundary` to `avasana` produces the separate pause readout. Select the second
root with both `root_lexeme=bhU` and `root_sense=being`; select the middle-pada
root with `root_lexeme=labh` and `root_sense=obtain`. Set both
`agent_number` and `verb_number` to `dual` or `plural` for the other two
admitted frames. The code calls
T63's resolver before pause rules, T64 or T66's verbal derivation, T68's
role/case assignment and T67's junction rules, with two locally scoped additions for
8.3.17 and 8.3.22, guarded to the three selected consonant onsets. It computes
forms through those paths and checks them against the eighteen declared
readouts. The source oracle is an acceptance
check, not the generator. [Focused controls](test_vertical_slice.py) cover the
pause distinction, incompatible agreement, outside-domain inputs and
deliberate removal of 6.1.114 or 8.3.22. This second root is a new
cross-family composition of existing forms, with **zero** new written-census
positions or readings. The `labh` extension similarly composes existing T66
forms and earns no fresh written-census credit.

## Local native specialization on the composed path

This is a finite instance of [PG14's constructed cut-path
carrier](grammar_construction/NATIVE_OPERATOR_LIFT.md), with its exact
assumptions. Let `I` be the eighteen admitted `(root/sense, agent number, boundary)` inputs.
For each, let a history label retain the source lexical IDs, kāraka and
agreement features, nominal and verbal affix identities, each before/after
sound state, selected boundary, rule IDs and source witnesses. Let `H` contain
the finite prefixes of the eighteen runtime event paths. The rejected mismatched
number and unsupported bare-surface examples can occupy two further input
grades; they have no licensed sound-derivation edge. This finite selected
carrier is not a partition of every possible Sanskrit request.

Use PG14's native cut field `C`, involution and free finite path algebra
`B = C⟨z_e,z_e* : e in E⟩` for the **typed events of these histories**. Its
empty-word homomorphism `ε: B → C` sends each residue letter to zero. For a
source/target history edge `e: h → k`, the admitted right-module action is
`T_e,λ(e_h a) = e_k (1 + z_e)a`; its zero-reading has scalar payload one.
Coordinate cuts on the eighteen input grades, on their boundary choices and on
the two refusal grades have the complementary cuts declared in PG14. A rule
guard reads the retained grade and source history, not a residue coefficient.

For one edge, the typed specialization equation is

`π_0,k T_e,λ(e_h a) = e_k ε((1+z_e)a) = e_k ε(a) = T_e,0 π_0,h(e_h a)`.

The runtime orders semantic assignment, nominal construction, verbal
construction and then the boundary-dependent junction. Represent their
intermediate records as a tuple, updating one component at each event while
carrying the others unchanged. The displayed equality composes through that
finite sequence because `ε` preserves products and sums, and every chosen
guard sees the same history before and after specialization. Thus on each
declared input/output type, `π_0,Z F_λ = F_0 π_0,I`. On a unit input each
event payload has constant coefficient one, so none of the eighteen labelled
accepted paths vanishes. The refusal cuts remain distinct from accepted
paths. This is **exact labelled-path recovery inside this chosen algebraic
instance**, not a proof that the Python program implements `B`.

The boundary is load-bearing. A map that first freezes the avasāna surface
`rāmaḥ` and then attempts to join the next word has discarded the `su/s/ru`
history needed at 6.1.114. For plural the `rāmās → rāmāru → rāmāy → rāmā`
sequence similarly retains the dropped `y` as an event. The PG14 projection
retains both histories; a projection to visible letters alone does not obey
this chosen grammar specialization contract. No Hilbert representation,
physical clock, new general rule-priority theorem or global Sanskrit
correctness follows from this eighteen-input construction.

## Closure ledger

| Gate | State for this profile |
| --- | --- |
| Five source components | Inherited from T63, T64, T66, T68 and T67 with their original claim boundaries; the joined outputs have rule explanations. Direct printed sentence witnesses exist for some earlier examples; the `labh` sentences are composition inferences. |
| Written cross-family interface | **Specified** for three roots, two padas, three agreement frames and two boundary policies. Rule-wide scope, independent full path comparison and other sentence frames stay Open. |
| Native full-family lift | **Written for these eighteen finite inputs** as an instance of PG14's declared algebra and history grades. A runtime realization of the native algebra and a global grammar bridge remain Open. |
| Runtime | **Implemented for the three selected roots, two padas and three declared numbers only** by composing T63/T64/T66/T68/T67 and two guarded plural junction events. Its history trace includes raw `ru` and tests refuse a missing junction rule. Broader grammar implementation remains Open. |
| Independent validation | The isolated forms agree with the cited independent teaching tables, with direct `gam`/`bhū` singular/plural external examples and an `l`-onset sandhi parallel for `labh`. The `labh` joined sentences and the new duals are bounded inferences; exact sentence attestations and a wider independent review of all source paths and implementation soundness remain Open. |

This is the first vertical integration target, not a declaration that the
eight [remaining grammar packages](COVERAGE_AND_GATES.md#remaining-grammar-work-in-dependency-order)
are finished. In particular source gates S1–S7 remain in the [backlog](WRITTEN_BACKLOG.md),
including the four unresolved Uṇādi 4.105 lexical assignments. Their
different printed suffix spellings cannot be closed by matching a surface
word or a slot number.
