import unittest
import spacy
from language_extractor_spacy import compile_safe,decide

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.nlp=spacy.load('en_core_web_sm',disable=['ner'])
    def decision(self,a,b): return decide(compile_safe(self.nlp(a))[0],compile_safe(self.nlp(b))[0])
    def test_voice(self):
        self.assertEqual(self.decision('The doctor sees the patient.','The patient is seen by the doctor.'),'entailment')
    def test_progressive_voice(self):
        self.assertEqual(self.decision('The doctor is examining the patient.','The patient is being examined by the doctor.'),'entailment')
    def test_polarity(self):
        self.assertEqual(self.decision('The doctor sees the patient.','The doctor does not see the patient.'),'contradiction')
    def test_role_reversal(self):
        self.assertIsNone(self.decision('The doctor sees the patient.','The patient sees the doctor.'))
    def test_tense(self):
        self.assertIsNone(self.decision('The doctor saw the patient.','The doctor sees the patient.'))
    def test_modal(self):
        self.assertIsNone(self.decision('The doctor might see the patient.','The doctor sees the patient.'))
    def test_adjunct(self):
        self.assertIsNone(self.decision('The doctor sees the patient in the room.','The doctor sees the patient.'))
    def test_embedding(self):
        self.assertIsNone(self.decision('The doctor says that the patient left.','The patient left.'))
    def test_quantifier(self):
        self.assertIsNone(self.decision('The doctor sees every patient.','The doctor sees the patient.'))
    def test_question(self):
        self.assertIsNone(self.decision('Does the doctor see the patient?','The doctor sees the patient.'))
if __name__=='__main__':unittest.main()
