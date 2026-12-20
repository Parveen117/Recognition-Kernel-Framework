import unittest
import numpy as np
from integrated_recognition import prepare,features,flatten,threshold,is_cal

def qa(question,evidence):
    return {"task_type":"QA","source_info":{"question":question,"passages":evidence},
            "prompt":question+"\nBear in mind that the source is the only evidence."}
class IntegratedControls(unittest.TestCase):
    def test_relation_binding(self):
        s=prepare(qa("How many apples did Alice receive?","Alice received 5 apples. Bob received 12 oranges."))
        c1,r1,q1=features(s,"Alice received 5 apples.")
        c2,r2,q2=features(s,"Alice received 12 apples.")
        self.assertEqual(c1,c2)
        self.assertGreater(r1[3],r2[3])
        self.assertGreater(r1[9],r2[9])
    def test_question_not_evidence(self):
        a="Alice received 12 apples."
        x=features(prepare(qa("Did Alice receive 12 apples?","Alice received 5 apples.")),a)
        y=features(prepare(qa("How many apples?","Alice received 5 apples.")),a)
        self.assertEqual(x[0],y[0])
        self.assertEqual(x[1],y[1])
        self.assertNotEqual(x[2],y[2])
        self.assertEqual(x[0][13],0.)
    def test_null_and_indices_not_facts(self):
        source={"task_type":"Data2txt","source_info":{"service":None,"menu":["tea","coffee"]},"prompt":"Write 100 - 200 words. Structured data:"}
        task,q,p,text,units,nulls=prepare(source)
        self.assertNotIn("service",text)
        self.assertNotIn("0",text)
        self.assertNotIn("1",text)
        self.assertTrue(nulls)
    def test_passage_index_not_fact(self):
        x=prepare(qa("How many?","passage 1: apples\npassage 2: oranges"))
        self.assertNotIn("1",x[3]);self.assertNotIn("2",x[3])
    def test_threshold_calibration(self):
        y=np.array([0,1,1,0]);p=np.array([.2,.7,.8,.9])
        self.assertEqual(threshold(y,p,.95),.7)
        self.assertEqual(threshold(y,p,"balanced"),.7)
    def test_split_stable_for_source(self):
        self.assertEqual(is_cal("same-source"),is_cal("same-source"))
if __name__=="__main__":unittest.main()
