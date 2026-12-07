"""Source and refusal checks for the first composed grammar profile."""

from __future__ import annotations

import unittest

from proof_lab import pada_to_line_external_sandhi as junction
from research.panini_grammar.vertical_slice import DEFAULT_REQUEST, PROFILE_JUNCTION_RULES, generate


class VerticalSliceTests(unittest.TestCase):
    def test_joined_source_path_retains_ru_and_the_verb(self) -> None:
        result = generate(DEFAULT_REQUEST.copy())
        self.assertEqual(result["status"], "licensed")
        # Kielhorn §35(a) and the 6.1.114 commentary independently give this
        # joined word; T64 gives the isolated gam form.
        self.assertEqual(result["readout"]["joined"], "rāmo gacchati")
        self.assertEqual(result["readout"]["verb"], "gacchati")
        events = result["events"]["junction"]
        self.assertEqual([e["rule"] for e in events], ["8.2.66", "6.1.114", "6.1.87"])
        self.assertEqual(events[0]["after"]["padas"][0][-1], "ru")
        self.assertEqual(result["events"]["karaka"][-1]["rule"], "2.3.46")

    def test_pause_is_a_different_boundary_not_a_rival_joined_form(self) -> None:
        result = generate({**DEFAULT_REQUEST, "boundary": "avasana"})
        self.assertEqual(result["readout"], {"nominal": "rāmaḥ", "verb": "gacchati", "joined": None})
        self.assertEqual([e["rule"] for e in result["events"]["junction"]], ["8.2.66", "8.3.15"])

    def test_dual_and_plural_keep_their_own_affix_and_junction_histories(self) -> None:
        dual = generate({**DEFAULT_REQUEST, "agent_number": "dual", "verb_number": "dual"})
        plural = generate({**DEFAULT_REQUEST, "agent_number": "plural", "verb_number": "plural"})
        self.assertEqual(dual["readout"]["joined"], "rāmau gacchataḥ")
        self.assertEqual(dual["events"]["junction"], [])
        self.assertEqual(plural["readout"]["joined"], "rāmā gacchanti")
        self.assertEqual([e["rule"] for e in plural["events"]["junction"]],
                         ["8.2.66", "8.3.17", "8.3.22"])
        self.assertEqual(plural["events"]["junction"][0]["after"]["padas"][0][-1], "ru")

    def test_bhu_uses_same_nominal_but_a_different_verbal_path_and_onset(self) -> None:
        # T64 independently constructs the bhU paradigm, while 6.1.114
        # admits the bh onset and 8.3.17/22 admit the long-a plural seam.
        bhU = {**DEFAULT_REQUEST, "root_lexeme": "bhU", "root_sense": "being"}
        expected = {
            "singular": ("rāmo bhavati", ["8.2.66", "6.1.114", "6.1.87"]),
            "dual": ("rāmau bhavataḥ", []),
            "plural": ("rāmā bhavanti", ["8.2.66", "8.3.17", "8.3.22"]),
        }
        for number, (joined, path) in expected.items():
            result = generate({**bhU, "agent_number": number, "verb_number": number})
            self.assertEqual(result["status"], "licensed")
            self.assertEqual(result["readout"]["joined"], joined)
            self.assertEqual([event["rule"] for event in result["events"]["junction"]], path)
            paused = generate({**bhU, "agent_number": number, "verb_number": number,
                               "boundary": "avasana"})
            self.assertEqual(paused["readout"]["joined"], None)
            self.assertEqual(paused["readout"]["nominal"],
                             {"singular": "rāmaḥ", "dual": "rāmau", "plural": "rāmāḥ"}[number])
        without_lopa = [r for r in PROFILE_JUNCTION_RULES if r[0] != "8.3.22"]
        with self.assertRaisesRegex(AssertionError, "independent source profile"):
            generate({**bhU, "agent_number": "plural", "verb_number": "plural"},
                     sandhi_rules=without_lopa)

    def test_labh_atmanepada_is_not_a_parasmaipada_relabel(self) -> None:
        labh = {**DEFAULT_REQUEST, "root_lexeme": "labh", "root_sense": "obtain"}
        for number, joined, verb, junction_rules in [
            ("singular", "rāmo labhate", "labhate", ["8.2.66", "6.1.114", "6.1.87"]),
            ("dual", "rāmau labhete", "labhete", []),
            ("plural", "rāmā labhante", "labhante", ["8.2.66", "8.3.17", "8.3.22"]),
        ]:
            frame = {**labh, "agent_number": number, "verb_number": number}
            result = generate(frame)
            self.assertEqual(result["status"], "licensed")
            self.assertEqual((result["readout"]["joined"], result["readout"]["verb"]),
                             (joined, verb))
            self.assertEqual([e["rule"] for e in result["events"]["junction"]], junction_rules)
            self.assertTrue(all(e["source"] == "T66/PG1" for e in result["events"]["verbal"]))
            self.assertIn("3.4.79", [e["rule"] for e in result["events"]["verbal"]])
            if number == "dual":
                self.assertEqual([e["rule"] for e in result["events"]["verbal"]][-3:],
                                 ["7.2.81", "6.1.66", "6.1.87"])
            paused = generate({**frame, "boundary": "avasana"})
            self.assertEqual(paused["readout"]["joined"], None)
            self.assertEqual(paused["readout"]["nominal"],
                             {"singular": "rāmaḥ", "dual": "rāmau", "plural": "rāmāḥ"}[number])
        self.assertEqual(generate({**labh, "root_sense": "motion"})["status"], "unsupported")
        self.assertEqual(generate({**labh, "agent_number": "dual"})["status"], "rejected")

    def test_missing_essential_junction_rule_refuses_to_certify(self) -> None:
        without_hasi = [r for r in PROFILE_JUNCTION_RULES if r[0] != "6.1.114"]
        with self.assertRaisesRegex(AssertionError, "independent source profile"):
            generate(DEFAULT_REQUEST.copy(), sandhi_rules=without_hasi)
        without_lopa = [r for r in PROFILE_JUNCTION_RULES if r[0] != "8.3.22"]
        with self.assertRaisesRegex(AssertionError, "independent source profile"):
            generate({**DEFAULT_REQUEST, "agent_number": "plural", "verb_number": "plural"},
                     sandhi_rules=without_lopa)

    def test_unsupported_and_rejected_are_separate(self) -> None:
        self.assertEqual(generate({**DEFAULT_REQUEST, "input_kind": "surface"})["status"], "unsupported")
        self.assertEqual(generate({**DEFAULT_REQUEST, "root_lexeme": "bhU"})["status"], "unsupported")
        self.assertEqual(generate({**DEFAULT_REQUEST, "root_lexeme": "bhU", "root_sense": "being"})["status"], "licensed")
        self.assertEqual(generate({**DEFAULT_REQUEST, "verb_number": "dual"})["status"], "rejected")
        self.assertEqual(generate({**DEFAULT_REQUEST, "agent_number": "many"})["status"], "unsupported")
        self.assertEqual(generate({**DEFAULT_REQUEST, "boundary": ["samhita"]})["status"], "unsupported")


if __name__ == "__main__":
    unittest.main()
