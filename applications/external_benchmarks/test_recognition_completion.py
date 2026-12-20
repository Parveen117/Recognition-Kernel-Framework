import unittest
from copy import deepcopy
import random
from recognition_completion import digest,solve,verify,scenarios

class CompletionControls(unittest.TestCase):
    def test_qualified_adaptive_advantage(self):
        w,c,e=scenarios()['question_review']; r=solve(w,c,e)
        self.assertEqual(r['status'],'unresolved')
        self.assertEqual(r['minimum_static']['cost'],4)
        self.assertEqual(r['minimum_adaptive']['worst_case_cost'],3)
        self.assertTrue(verify(w,c,e,r))
    def test_quantum_alternative_readout(self):
        w,c,e=scenarios()['quantum_distribution'];r=solve(w,c,e)
        self.assertEqual(set(r['possible_targets']),{'0','1'})
        self.assertEqual(r['minimum_static']['probes'],['X_plus_probability'])
        self.assertTrue(verify(w,c,e,r))
    def test_quantum_z_only_is_irreducible(self):
        w,c,e=scenarios()['quantum_Z_only'];r=solve(w,c,e)
        self.assertIsNone(r['minimum_static'])
        self.assertIsNone(r['minimum_adaptive'])
        self.assertEqual(set(r['irreducible_witness']),{'plus','minus'})
        self.assertTrue(verify(w,c,e,r))
    def test_completed_and_inconsistent(self):
        w,c,e=scenarios()['quantum_distribution']
        r=solve(w,c,dict(e,X_plus_probability='1'))
        self.assertEqual((r['status'],r['possible_targets'],r['minimum_adaptive']['worst_case_cost']),('resolved',['1'],0))
        self.assertTrue(verify(w,c,dict(e,X_plus_probability='1'),r))
        bad=dict(e,X_plus_probability='unavailable-value'); r=solve(w,c,bad)
        self.assertEqual(r['status'],'inconsistent_model')
        self.assertTrue(verify(w,c,bad,r))
    def test_mutation_rehash_not_enough(self):
        w,c,e=scenarios()['question_review']; r=solve(w,c,e)
        broken=deepcopy(r);broken['minimum_static']['cost']=1
        broken['certificate_sha256']=digest({k:v for k,v in broken.items() if k!='certificate_sha256'})
        self.assertFalse(verify(w,c,e,broken))
        broken=deepcopy(r);broken['minimum_adaptive']['tree']['branches']['A']={'target':'supported'}
        broken['certificate_sha256']=digest({k:v for k,v in broken.items() if k!='certificate_sha256'})
        self.assertFalse(verify(w,c,e,broken))
    def test_valid_but_nonminimal_plan(self):
        w,c,e=scenarios()['question_review'];r=solve(w,c,e)
        # A physically valid policy that wastes a unit by beginning with review_A.
        r['minimum_adaptive']={'worst_case_cost':4,'tree':{'probe':'review_A','branches':{
            'supported':{'target':'supported'},'refuted':{'target':'refuted'},
            'not-applicable':{'probe':'review_B','branches':{'supported':{'target':'supported'},'refuted':{'target':'refuted'}}}}}}
        r['certificate_sha256']=digest({k:v for k,v in r.items() if k!='certificate_sha256'})
        self.assertFalse(verify(w,c,e,r))
    def test_fixed_random_small_crosschecks(self):
        rng=random.Random(20261220)
        for _ in range(100):
            probes={f'p{i}':rng.randint(1,4) for i in range(4)}
            w=[dict(id=str(i),target=str(rng.randrange(2)),readings={p:str(rng.randrange(3)) for p in probes}) for i in range(6)]
            e={} if rng.randrange(2) else {'p0':str(rng.randrange(3))}
            r=solve(w,probes,e)
            self.assertTrue(verify(w,probes,e,r))
            if r['minimum_adaptive'] is not None:
                self.assertLessEqual(r['minimum_adaptive']['worst_case_cost'],r['minimum_static']['cost'])
    def test_reject_duplicate_and_unknown(self):
        w,c,e=scenarios()['quantum_distribution']
        with self.assertRaises(ValueError):solve(w+w,c,e)
        with self.assertRaises(ValueError):solve(w,c,{'unknown':'1'})

if __name__=='__main__':unittest.main()
