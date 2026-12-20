import unittest
from model_adequacy_challenge import challenge,fixture,verify_challenge
from recognition_completion import digest
class AdequacyControls(unittest.TestCase):
    def setUp(self):self.a,self.b,self.c=fixture()
    def test_confident_nominal_answer_not_commitment(self):
        r=challenge(self.a,self.b,self.c,{"XX":"1","YX":"0"})
        self.assertEqual(r["nominal_answer"],"GHZ_plus_phase")
        self.assertIsNone(r["scoped_answer"])
        self.assertEqual(r["status"],"challenge_required")
        self.assertEqual(r["next_challenge_probe"],"ZZ")
    def test_outside_rejected(self):
        r=challenge(self.a,self.b,self.c,{"XX":"1","YX":"0","ZZ":"0"})
        self.assertEqual(r["status"],"nominal_model_rejected")
        self.assertIsNone(r["scoped_answer"])
    def test_scope_only(self):
        r=challenge(self.a,self.b,self.c,{"XX":"1","YX":"0","ZZ":"1"})
        self.assertEqual(r["status"],"declared_alternatives_excluded")
        self.assertEqual(r["scoped_answer"],"GHZ_plus_phase")
        self.assertEqual(r["evidence_scope"],"DECLARED_FINITE_MODELS_ONLY")
    def test_indistinguishable_alternative(self):
        self.b[0]["readings"]["ZZ"]="1"
        r=challenge(self.a,self.b,self.c,{"XX":"1","YX":"0"})
        self.assertEqual(r["status"],"unidentifiable_with_declared_probes")
        self.assertIsNotNone(r["membership_certificate"]["irreducible_witness"])
    def test_outside_expanded_model(self):
        r=challenge(self.a,self.b,self.c,{"XX":"-1"})
        self.assertEqual(r["status"],"expanded_model_inconsistent")
    def test_tamper(self):
        o={"XX":"1","YX":"0"};r=challenge(self.a,self.b,self.c,o)
        self.assertTrue(verify_challenge(self.a,self.b,self.c,o,r))
        r["scoped_answer"]="GHZ_plus_phase";r["sha256"]=digest({k:v for k,v in r.items() if k!="sha256"})
        self.assertFalse(verify_challenge(self.a,self.b,self.c,o,r))
if __name__=="__main__":unittest.main()
