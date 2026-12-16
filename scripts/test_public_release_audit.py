"""Regressions for reviewed contexts without exempting their files or neighbors."""

import unittest

from scripts.public_release_audit import REVIEWED_RH_DENIALS, REVIEWED_SOURCE_LINES, ROOT, audit_text


class PublicReleaseAuditTests(unittest.TestCase):
    path = "papers/rkf_completed_weil_endpoint/development/SE19_RETAINED_RESIDUAL_POLE_RECOVERY.md"
    positive = "RH is " + "proved."

    def setUp(self):
        self.denial = REVIEWED_RH_DENIALS[self.path][0]

    def test_actual_immutable_packet_is_not_an_overclaim(self):
        source = (ROOT / self.path).read_text(encoding="utf-8")
        self.assertIn(self.denial, source)
        self.assertEqual(audit_text(self.path, source), [])

    def test_missing_negation_is_rejected(self):
        findings = audit_text(self.path, self.denial.replace("No smaller", "A smaller"))
        self.assertEqual([f[0] for f in findings], ["rh_overclaim"])
        self.assertEqual(findings[0][2], 2)

    def test_changed_wording_requires_review(self):
        findings = audit_text(self.path, self.denial.replace("anchor", "bound"))
        self.assertEqual([f[0] for f in findings], ["rh_overclaim"])

    def test_exception_is_limited_to_its_reviewed_path(self):
        findings = audit_text("README.md", self.denial)
        self.assertEqual([f[0] for f in findings], ["rh_overclaim"])

    def test_additional_claim_on_same_line_is_rejected(self):
        findings = audit_text(self.path, self.denial + " " + self.positive)
        self.assertEqual([f[0] for f in findings], ["rh_overclaim"])
        self.assertEqual(findings[0][2], 2)

    def test_additional_claim_on_next_line_is_rejected(self):
        findings = audit_text(self.path, self.denial + "\n" + self.positive)
        self.assertEqual([f[0] for f in findings], ["rh_overclaim"])
        self.assertEqual(findings[0][2], 3)

    def test_other_audit_categories_still_apply(self):
        token = "ghp_" + "a" * 24
        findings = audit_text(self.path, self.denial + "\n" + token)
        self.assertEqual([f[0] for f in findings], ["github_token"])


    def test_vasu_quotations_only_at_reviewed_wording_and_path(self):
        for path in REVIEWED_SOURCE_LINES:
            with self.subTest(path=path):
                lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
                quoted, = [line for line in lines if audit_text("other.json", line)
                           and not audit_text(path, line)]
                self.assertEqual(audit_text(path, quoted), [])
                self.assertEqual(audit_text("other.json", quoted)[0][0], "loaded_language")
                self.assertEqual(audit_text(path, quoted + " changed")[0][0], "loaded_language")
                token = "ghp_" + "x" * 24
                self.assertEqual(audit_text(path, quoted + "\n" + token)[0][0], "github_token")


class EnvironmentalApplicationAuditTests(unittest.TestCase):
    label = "Poll" + "ution"
    expected_counts = {"GLOBAL_APPLICATIONS.md": 1, "global_applications.py": 2}

    @classmethod
    def setUpClass(cls):
        cls.sources = {
            path: (ROOT / path).read_text(encoding="utf-8")
            for path in cls.expected_counts
        }
        # Use the actual application records, independently of the audit's rules.
        cls.records = [
            (path, line)
            for path, source in cls.sources.items()
            for line in source.splitlines()
            if cls.label in line
        ]

    def test_actual_environmental_applications_pass(self):
        for path, expected in self.expected_counts.items():
            with self.subTest(path=path):
                self.assertEqual(sum(p == path for p, _ in self.records), expected)
                self.assertEqual(audit_text(path, self.sources[path]), [])

    def test_reviewed_records_allow_line_endings_and_different_line_numbers(self):
        for path, line in self.records:
            for ending in ("", "\n", "\r\n"):
                with self.subTest(path=path, line=line, ending=ending):
                    self.assertEqual(audit_text(path, "Heading\n" + line + ending), [])

    def test_environmental_context_is_limited_to_its_reviewed_path(self):
        for path, line in self.records:
            for other in ("README.md", *self.expected_counts):
                if other == path:
                    continue
                with self.subTest(path=path, other=other, line=line):
                    findings = audit_text(other, line)
                    self.assertEqual([f[0] for f in findings], ["loaded_language"])

    def test_changed_environmental_context_requires_review(self):
        for path, line in self.records:
            changed = (line.replace("air quality", "proof quality")
                       .replace("Air quality", "Proof quality")
                       .replace("Emissions inventory", "Theorem inventory"))
            with self.subTest(path=path, line=line):
                self.assertNotEqual(changed, line)
                findings = audit_text(path, changed)
                self.assertEqual([f[0] for f in findings], ["loaded_language"])

    def test_changed_environmental_label_requires_review(self):
        labels = ("poll" + "ution", "POLL" + "UTION", "Poll" + "utions",
                  "Poll" + "uted", "Poll" + "uting")
        for path, line in self.records:
            for label in labels:
                with self.subTest(path=path, line=line, label=label):
                    findings = audit_text(path, line.replace(self.label, label))
                    self.assertEqual([f[0] for f in findings], ["loaded_language"])

    def test_reviewed_record_must_start_at_its_original_column(self):
        for path, line in self.records:
            for prefix in (" ", "Other context: "):
                with self.subTest(path=path, line=line, prefix=prefix):
                    findings = audit_text(path, prefix + line)
                    self.assertEqual([f[0] for f in findings], ["loaded_language"])

    def test_additional_loaded_language_on_same_or_next_line_is_rejected(self):
        phrases = (
            "contam" + "inated reasoning", "CONTAM" + "INATION",
            "poll" + "uted theorem", "POLL" + "UTING proofs",
            "viol" + "ent proof", "ene" + "my theorem", "tru" + "th machine",
        )
        for path, line in self.records:
            for phrase in phrases:
                for separator, number in ((" ", 1), ("\n", 2)):
                    with self.subTest(path=path, line=line, phrase=phrase,
                                      separator=separator):
                        findings = audit_text(path, line + separator + phrase)
                        self.assertEqual([(f[0], f[2]) for f in findings],
                                         [("loaded_language", number)])

    def test_only_first_reviewed_label_is_exempt_on_a_line(self):
        for path, line in self.records:
            for extra in (self.label, line):
                with self.subTest(path=path, line=line, extra=extra):
                    findings = audit_text(path, line + " " + extra)
                    self.assertEqual([(f[0], f[2]) for f in findings],
                                     [("loaded_language", 1)])

    def test_all_other_categories_still_apply_on_same_or_next_line(self):
        hazards = (
            ("rh_overclaim", "RH is " + "proved."),
            ("windows_user_path", "C:" + "\\Users\\" + "Example"),
            ("github_token", "ghp_" + "x" * 24),
            ("github_token", "github_pat_" + "x" * 24),
            ("openai_like_key", "sk-" + "x" * 24),
            ("aws_access_key", "AKIA" + "A" * 16),
            ("private_address_marker", "Correspondence" + " Address"),
            ("private_address_marker", "House" + " No. 47"),
            ("private_address_marker", "Pocket" + "-47"),
            ("private_address_marker", "Sector" + "-47 Rohini"),
        )
        for path, line in self.records:
            for category, hazard in hazards:
                for separator, number in ((" ", 1), ("\n", 2)):
                    with self.subTest(path=path, line=line, category=category,
                                      hazard=hazard, separator=separator):
                        findings = audit_text(path, line + separator + hazard)
                        self.assertEqual([(f[0], f[2]) for f in findings],
                                         [(category, number)])

    def test_combined_hazards_remain_visible_on_a_reviewed_line(self):
        extra = " ".join(("poll" + "uted theorem", "RH is " + "proved.",
                          "ghp_" + "x" * 24))
        for path, line in self.records:
            with self.subTest(path=path, line=line):
                findings = audit_text(path, line + " " + extra)
                self.assertCountEqual([f[0] for f in findings],
                                      ["loaded_language", "rh_overclaim", "github_token"])
                self.assertTrue(all(f[2] == 1 for f in findings))

    def test_new_environmental_wording_still_requires_review(self):
        for path in self.expected_counts:
            with self.subTest(path=path):
                findings = audit_text(path, "Air poll" + "ution monitoring.")
                self.assertEqual([f[0] for f in findings], ["loaded_language"])


if __name__ == "__main__":
    unittest.main()
