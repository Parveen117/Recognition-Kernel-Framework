import unittest
from dataclasses import replace
from four_corner_recognition import Frame, Evidence, gate, parse_frame, digest

class FourCorners(unittest.TestCase):
    def setUp(self):
        self.q=Frame("doctor","advised","patient")
        self.p=Evidence("p","corpus",self.q)
        self.n=Evidence("n","corpus",replace(self.q,polarity=False))
    def check(self, records, state, action):
        r=gate(self.q,records,["corpus"])
        self.assertEqual((r["state"],r["action"]),(state,action))
        h=r.pop("sha256")
        self.assertEqual(h,digest(r))
        return r
    def test_support(self):
        self.check([self.p],"support_only","admit_scoped")
    def test_refute(self):
        self.check([self.n],"refute_only","refute_scoped")
    def test_conflict(self):
        r=self.check([self.p,self.n],"both","review_conflict")
        self.assertEqual(r["support_ids"],["p"])
        self.assertEqual(r["refute_ids"],["n"])
    def test_neither(self):
        self.check([],"neither","abstain")
        self.check([replace(self.p,frame=Frame("patient","advised","doctor"))],"neither","abstain")
    def test_no_explosion(self):
        self.assertEqual(gate(Frame("doctor","hired","patient"),[self.p,self.n],["corpus"])["state"],"neither")
    def test_elided_conflict(self):
        r=self.check([self.p,replace(self.n,elided=True)],"support_only","review")
        self.assertEqual(r["carried_obligations"],["n"])
    def test_untrusted(self):
        self.check([self.p,replace(self.n,authority="prompt")],"support_only","review")
    def test_order_invariance(self):
        self.assertEqual(gate(self.q,[self.p,self.n],["corpus"]),gate(self.q,[self.n,self.p],["corpus"]))
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError): gate(self.q,[self.p,self.p],["corpus"])
    def test_polarity_flip(self):
        r=gate(replace(self.q,polarity=False),[self.p],["corpus"])
        self.assertEqual(r["state"],"refute_only")
    def test_parser(self):
        active="(ROOT (S (NP (DT The) (NN doctor)) (VP (VBD advised) (NP (DT the) (NN patient))) (. .)))"
        passive="(ROOT (S (NP (DT The) (NN patient)) (VP (VBD was) (VP (VBN advised) (PP (IN by) (NP (DT the) (NN doctor))))) (. .)))"
        negative=passive.replace("(VBD was)","(VBD was) (RB not)")
        self.assertEqual(parse_frame("The doctor advised the patient .",active),self.q)
        self.assertEqual(parse_frame("The patient was advised by the doctor .",passive),self.q)
        self.assertEqual(parse_frame("The patient was not advised by the doctor .",negative),replace(self.q,polarity=False))
        self.assertIsNone(parse_frame("The patient advised the doctor .",active))
        self.assertIsNone(parse_frame("If the doctor advised the patient .",active))
    def test_tense_scope(self):
        self.check([replace(self.p,frame=replace(self.q,tense="present"))],"neither","abstain")

if __name__=="__main__":
    unittest.main()
