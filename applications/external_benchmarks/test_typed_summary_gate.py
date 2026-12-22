"""Local checks for the MR-01 application. External replay is separate."""
import json
import tempfile
import unittest
from pathlib import Path
from itertools import product

from typed_summary_gate import conventional, cohort, typed_gate, verify


class TestSummaryGate(unittest.TestCase):
    ref = "East port stored 12 crates. West office logged 9 letters."

    def test_common_witness(self):
        result = typed_gate(self.ref, self.ref, True)
        self.assertTrue(result["clear"])
        self.assertEqual(result["witnesses"], [0, 1])

    def test_number_swap(self):
        bad = "East port stored 9 crates. West office logged 12 letters."
        self.assertEqual(typed_gate(self.ref, bad, True)["residues"]["local_number"], 2)

    def test_polarity_and_number_require_same_sentence(self):
        source = "Mill did not report 7 units. Mill did report 8 units."
        result = typed_gate(source, "Mill did report 7 units.", True)
        self.assertFalse(result["clear"])
        self.assertEqual(result["residues"]["local_polarity"], 1)

    def test_no_override_or_empty_evidence(self):
        for state in (False, None, 1, "yes"):
            self.assertFalse(typed_gate(self.ref, self.ref, state)["clear"])
        for source, answer in (("", self.ref), (self.ref, "  "), ("1", "1")):
            self.assertFalse(typed_gate(source, answer, True)["clear"])

    def test_conventional_equality(self):
        parts = ("", "East port", "12 crates", "East port did not store 12 crates",
                 "East port stored 9 crates", "Unknown content", self.ref)
        for s, a, gate in product(parts, parts, (True, False)):
            self.assertEqual(typed_gate(s, a, gate)["clear"], conventional(s, a, gate))

    def test_known_role_blindness(self):
        # Deliberate counterexample to any claim of semantic verification.
        self.assertTrue(typed_gate("Alice visited Bob.", "Bob visited Alice.", True)["clear"])

    def test_ordered_role_repair(self):
        import ordered_role_control as control
        packet = control.run()
        self.assertEqual(packet, json.loads(Path(__file__).with_name("ordered_role_result.json").read_text()))
        self.assertEqual((packet["pairs"], packet["admitted"], packet["reversed_abstained"]),
                         (288, 144, 144))

    def test_incomplete_cohort(self):
        with self.assertRaisesRegex(ValueError, "cohort"):
            cohort(lambda _: [], "s", "r")

    def test_tampered_packet(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/"result.json"
            p.write_text(json.dumps({"responses": 900}))
            verify({"responses": 900}, p)
            with self.assertRaisesRegex(ValueError, "certificate"):
                verify({"responses": 899}, p)


if __name__ == "__main__":
    unittest.main()
