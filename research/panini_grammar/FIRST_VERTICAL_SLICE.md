# First cross-family profile · rāmo gacchati

7 December 2026 · Written implementation handoff after PG1001. This is **not**
PG1002, a new word-position credit, an executable generator, or a claim that
the full grammar is complete. It names one already sourced input on which four
previously separate layers must agree, and records the acceptance boundary for
the existing Claude implementation assignment.

## Admitted input and readouts

| Field | Admitted value |
| --- | --- |
| Language and task | Classical Sanskrit, **generation** from a supplied semantic frame; unaccented prose, not unrestricted sentence analysis |
| Lexical inputs | The masculine a-stem `rāma`; the motion root `gam` in the selected bhvādi, parasmaipada policy of [T64](../../theorum/64_ting_lat_parasmaipada_theorem.md) |
| Event | One explicit singular agent Rāma; ordinary kartari present `laṭ`, third person (`prathama`), singular; no object, destination, preverb or derived stem |
| Boundaries | Nominal `rāma + su`, verbal `gam + śap + tip`, then a **pada** boundary; the joined readout declares saṃhitā before initial `g`; a separate readout declares avasāna after the nominal |
| Expected outputs | With avasāna, the nominal `rāmaḥ`; the isolated finite form `gacchati`; in the stated joined frame **`rāmo gacchati`**. These are different boundary policies, not three competing readings of the same fully specified input. |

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
3. In saṃhitā, preserve the nominal's source-final `s` rather than freezing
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
| The declared agent, `gam` and **saṃhitā** frame | `rāmo gacchati`, with separate nominal, verbal, kāraka and three junction events | Accepted joined path and source ownership |
| The same nominal with **avasāna** after it | `rāmaḥ` at the pause, with the finite word kept as a different requested segment | Boundary input is load-bearing; it is not a rival joined form |
| The joined input after substituting a raw literal `rāmaḥ` with no `su` or derivation history | **Unsupported input**, unless an explicit, separately sourced analysis restores its lexical and boundary history | No reverse inference from a bare surface string |
| An unlisted stem, root, preverb, lakāra, register or accent | **Unsupported domain**; state the missing feature | This profile says nothing about its forms |
| One supplied agent marked singular with a requested dual `tiṅ` under this strict frame | **Rejected frame** with the contradictory agreement features | A genuinely inconsistent input differs from missing lexical evidence |
| A source-qualified input with two admitted histories but one visible spelling | Keep **both licensed analyses** and their provenance, do not collapse them by output string | Branch identity is not surface equality; the present one-path profile does not supply a second history |

The implementation should return structured status (`licensed`, `rejected`,
`unsupported`, or `ambiguous`), output and source-annotated event path. In a
larger parser, ambiguity can arise from another admitted lexical analysis;
this generation profile supplies only the declared input. The path should
retain the exact source-final `s`, ru substitution, boundary and selected
readout even when the output surface is `rāmo`.

## Closure ledger

| Gate | State for this profile |
| --- | --- |
| Four source components | Inherited from T63, T64, T68 and T67 with their original claim boundaries; the joined output has a direct rule explanation and a separate printed grammar example. |
| Written cross-family interface | **Specified** for this one frame and two boundary policies. Rule-wide scope, independent full path comparison and other sentence frames stay Open. |
| Native full-family lift | **Open** for the newly composed sentence path. The inherited native constructions do not automatically prove one global specialization equation for the combined carrier. Preserve source, complementary channels and history when constructing it. |
| Runtime and independent validation | **Open.** Claude's assigned implementation must realize the relation and statuses; compare both output and event path with independent source evidence. Existing finite certificates did not run this composed profile. |

This is the first vertical integration target, not a declaration that the
eight [remaining grammar packages](COVERAGE_AND_GATES.md#remaining-grammar-work-in-dependency-order)
are finished. In particular source gates S1–S7 remain in the [backlog](WRITTEN_BACKLOG.md),
including the four unresolved Uṇādi 4.105 lexical assignments. Their
different printed suffix spellings cannot be closed by matching a surface
word or a slot number.
