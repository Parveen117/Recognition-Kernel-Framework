import unittest
from fractions import Fraction
from pathlib import Path
import json
import numpy as np
from model_adequacy_real_digits import (upper_rank,accepted,candidate_sets,class_dist,eval_metrics,data,SOURCE_SHA256,digest)

class AdequacyTests(unittest.TestCase):
    def test_rank_and_small_calibration(self):
        self.assertEqual(upper_rank(list(range(19))), (18,17))
        self.assertEqual(upper_rank([1,2,3]),(4,None))
        self.assertTrue(accepted(500,None))
        self.assertTrue(accepted(4,4))
        self.assertFalse(accepted(5,4))
    def test_empty_single_ambiguous(self):
        s=np.array([[10,20],[3,20],[3,4]])
        self.assertEqual(candidate_sets(s,[0,1],[5,5]),[[],[0],[0,1]])
    def test_distance_known_only(self):
        fit=np.array([[0],[1],[2],[10],[11],[12]],dtype=np.int16)
        y=np.array([0,0,0,1,1,1])
        pc,glob,near=class_dist(np.array([[0],[12],[100]],dtype=np.int16),fit,y,[0,1])
        self.assertEqual(pc.tolist(),[[4,144],[144,4],[10000,8100]])
        self.assertEqual(near.tolist(),[0,1,1])
        self.assertEqual(glob.tolist(),[4,4,8100])
    def test_no_candidate_claims(self):
        m=eval_metrics([[0],[0,1],[],[1]],[0,0,9,9],[9])
        self.assertEqual((m["id_single"],m["id_ambiguous"],m["ood_nonempty"],m["ood_single"]),(1,1,1,1))
    def test_source_pin(self):
        X,y,h=data()
        self.assertEqual(X.shape,(1797,64))
        self.assertEqual(h,SOURCE_SHA256)
    def test_result_integrity(self):
        a=json.loads(Path(__file__).with_name("model_adequacy_real_digits_result.json").read_text())
        h=a.pop("certificate_sha256")
        self.assertEqual(h,digest(a))
        self.assertEqual(sum(f["ood_test_n"] for f in a["folds"]),1797)

if __name__=="__main__":unittest.main()
