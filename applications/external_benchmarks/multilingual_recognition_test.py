import unittest
from multilingual_recognition import decide, raw_clause, tokenise, lexical
from multilingual_recognition_stats import features
class RawLanguageControls(unittest.TestCase):
    def test_english_copula(self):
        self.assertEqual(decide("The officer is ready.","The officer is not ready.","en")[0],"contradiction")
    def test_scope(self):
        self.assertIsNone(decide("If the officer is ready, he can leave.","The officer is ready.","en")[0])
    def test_role(self):
        self.assertIsNone(decide("The officer is the judge.","The judge is not the officer.","en")[0])
    def test_hindi(self):
        self.assertEqual(decide("वह तैयार है।","वह तैयार नहीं है।","hi")[0],"contradiction")
    def test_hindi_scope(self):
        self.assertIsNone(decide("यदि वह तैयार है।","वह तैयार है।","hi")[0])
    def test_combining_marks(self):
        self.assertEqual(tokenise("वह तैयार नहीं है।","hi"),["वह","तैयार","नहीं","है"])
    def test_exact(self):
        self.assertEqual(decide("The officer is ready.","The officer is ready.","en")[0],"entailment")
        self.assertIsNone(decide("The officer is ready?","The officer is ready?","en")[0])
    def test_features(self):
        b,c=features("वह तैयार है।","वह तैयार नहीं है।","hi")
        self.assertGreater(len(c),len(b));self.assertEqual(c[:len(b)],b)
if __name__=="__main__":unittest.main()
