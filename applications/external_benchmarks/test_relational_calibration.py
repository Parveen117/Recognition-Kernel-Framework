import unittest
from recognition_completion import digest
from relational_calibration import fit_rank,verify_rank,admit_scores

class CalibrationControls(unittest.TestCase):
    def test_exact_rank(self):
        r=fit_rank([str(i) for i in range(36)],"1/10")
        self.assertEqual((r['rank'],r['score_threshold']),(34,"33"))
        self.assertTrue(verify_rank(r))
    def test_small_sample_admits_all(self):
        r=fit_rank(["0","1"],"1/10")
        self.assertIsNone(r['score_threshold'])
        self.assertEqual(admit_scores(r,{"a":"999","b":"-1"})["candidate_labels"],["a","b"])
    def test_rehashed_quantile_mutation(self):
        r=fit_rank(["0","1","2","3"],"1/2")
        r["score_threshold"]="0"
        r["sha256"]=digest({k:v for k,v in r.items() if k!="sha256"})
        self.assertFalse(verify_rank(r))
    def test_conditional_label_status(self):
        r=fit_rank(["0","1","2"],"1/2")
        self.assertEqual(admit_scores(r,{"a":"1","b":"2"})["status"],"statistical_singleton")
        self.assertEqual(admit_scores(r,{"a":"2","b":"2"})["status"],"statistical_empty")
        self.assertEqual(admit_scores(r,{"a":"0","b":"1"})["status"],"statistical_ambiguity")
        self.assertIn("MARGINAL",admit_scores(r,{"a":"1"})["commitment_scope"])
if __name__=="__main__":unittest.main()
