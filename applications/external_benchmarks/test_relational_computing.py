import copy
import unittest
from recognition_completion import digest, scenarios
from relational_computing import make_task, majority_fixture, evaluate, genesis, append, receipt, replay, execute_fixture, benchmark

class ControllerControls(unittest.TestCase):
    def setUp(self):
        w,c,_=scenarios()["quantum_distribution"]
        self.task=make_task("phase","future p0",w,c,4)
    def event(self,events,p,values,source="declared_fixture"):
        return append(self.task,events,p,source,values,evaluate(self.task,events)["head"])
    def test_target_not_assumed(self):
        r=evaluate(self.task,[])
        self.assertIsNone(r["target_value"])
        self.assertEqual(set(r["possible_targets"]),{"0","1"})
        self.assertEqual(r["next_probe"],"X_plus_probability")
    def test_uncertain_and_resolution(self):
        a=self.event([],"X_plus_probability",["0","1"])
        self.assertEqual(evaluate(self.task,a)["status"],"need_observation")
        b=self.event(a,"X_plus_probability",["1"])
        self.assertEqual(evaluate(self.task,b)["target_value"],"1")
        self.assertEqual(evaluate(self.task,b)["commitment_scope"],"DECLARED_MODEL_ONLY")
        self.assertEqual(len(a),1)
    def test_conflict_retained(self):
        a=self.event([],"X_plus_probability",["1"])
        b=self.event(a,"X_plus_probability",["0"])
        r=evaluate(self.task,b)
        self.assertEqual((r["status"],r["target_value"],r["constraints"]["X_plus_probability"]),("model_inconsistent",None,[]))
        self.assertEqual(len(b),2)
    def test_outside_model(self):
        a=self.event([],"X_plus_probability",["2"])
        self.assertEqual(evaluate(self.task,a)["status"],"model_inconsistent")
    def test_untrusted_and_stale(self):
        with self.assertRaises(ValueError):self.event([],"X_plus_probability",["1"],source="prompt")
        a=self.event([],"Z_p0",["1/2"])
        with self.assertRaises(ValueError):append(self.task,a,"X_plus_probability","declared_fixture",["1"],genesis(self.task))
    def test_budget(self):
        t=copy.deepcopy(self.task);t["budget"]=0
        self.assertEqual(evaluate(t,[])["status"],"budget_insufficient")
        with self.assertRaises(ValueError):append(t,[],"X_plus_probability","declared_fixture",["1"],genesis(t))
    def test_source_replay_separate(self):
        a=self.event([],"X_plus_probability",["1"]);r=receipt(self.task,a)
        self.assertTrue(replay(self.task,r))
        self.assertTrue(replay(self.task,r,lambda e:["1"]))
        self.assertFalse(replay(self.task,r,lambda e:["0"]))
    def test_rehashed_target_mutation(self):
        r=receipt(self.task,self.event([],"X_plus_probability",["1"]))
        r["result"]["target_value"]="0"
        r["receipt_sha256"]=digest({k:v for k,v in r.items() if k!="receipt_sha256"})
        self.assertFalse(replay(self.task,r))
    def test_chain_mutation_and_model_change(self):
        a=self.event([],"X_plus_probability",["1"]);r=receipt(self.task,a)
        r["events"][0]["possible_values"]=["0"]
        r["receipt_sha256"]=digest({k:v for k,v in r.items() if k!="receipt_sha256"})
        self.assertFalse(replay(self.task,r))
        r=receipt(self.task,a);t=copy.deepcopy(self.task);t["worlds"][0]["target"]="changed"
        self.assertFalse(replay(t,r))
    def test_matched_optimized_conventional(self):
        r=benchmark()["classical_majority"]
        self.assertTrue(r["all_controller_correct"] and r["all_optimized_conventional_correct"])
        self.assertEqual(r["relational_total_cost"],r["optimized_conventional_total_cost"])
        self.assertLess(r["relational_total_cost"],r["full_scan_total_cost"])
    def test_irreducible(self):
        w,c,_=scenarios()["quantum_Z_only"]; t=make_task("onlyZ","phase",w,c,10)
        r=evaluate(t,[])
        self.assertEqual(r["status"],"irreducible")
        self.assertIsNotNone(r["completion"]["irreducible_witness"])
    def test_no_fixture_identity_to_controller(self):
        t=majority_fixture(3);w=t["worlds"][0]
        r=execute_fixture(t,w)
        self.assertTrue(replay(t,r,lambda e:[w["readings"][e["probe"]]]))
        self.assertTrue(all(set(e)=={"seq","previous","probe","source","possible_values","event_sha256"} for e in r["events"]))
if __name__=="__main__":unittest.main()
