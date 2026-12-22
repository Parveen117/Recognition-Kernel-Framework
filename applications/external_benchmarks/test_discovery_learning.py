"""Independent split, label-oracle, coverage and finite-support controls."""
import hashlib
import json
import itertools
import unittest
from pathlib import Path
import numpy as np

from discovery_learning import PINS, METHODS, POLICIES, SEEDS, infer, full_support, select_cover

ROOT=Path(__file__).parent

class DiscoveryLearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cert=json.loads((ROOT/"discovery_learning_certificate.json").read_text())

    def test_split_label_budgets_and_independent_coverage(self):
        for name,ds in self.cert["datasets"].items():
            _,_,loader,ninitial,budget,_=PINS[name]
            data=loader()
            x,y=np.asarray(data.data),np.asarray(data.target)
            for fold in ds["folds"]:
                with self.subTest(dataset=name,seed=fold["seed"]):
                    initial,pool,cal,test=[np.asarray(fold[k],dtype=int) for k in
                                          ("initial","pool","calibration","test")]
                    sets=[set(v) for v in (initial,pool,cal,test)]
                    self.assertEqual(len(y),sum(map(len,sets)))
                    self.assertEqual(set(range(len(y))),set.union(*sets))
                    self.assertEqual(ninitial*len(np.unique(y)),len(initial))
                    features=fold["features"];bounds=np.array(fold["bounds"])
                    z=((x[:,features]>bounds[0]).astype(int)+(x[:,features]>bounds[1]).astype(int))
                    # Verify the thresholds genuinely came from the initial training population.
                    np.testing.assert_array_equal(bounds,np.quantile(x[initial][:,features],[1/3,2/3],axis=0))
                    near=np.count_nonzero(z[pool,None,:]!=z[None,pool,:],axis=2)<=1
                    base=(np.count_nonzero(z[pool,None,:]!=z[None,initial,:],axis=2)<=1).any(axis=1)
                    pool_index={int(v):i for i,v in enumerate(pool)}
                    for method,rec in fold["methods"].items():
                        repair=rec["repair"];selected=repair["selected"]
                        self.assertEqual(len(selected),0 if method=="initial" else budget)
                        self.assertEqual(len(set(selected)),len(selected))
                        self.assertTrue(set(selected)<=sets[1])
                        self.assertEqual(rec["label_count"],len(initial)+len(selected))
                        self.assertEqual(int(base.sum()),repair["supported_before"])
                        current=base.copy();remaining=set(range(len(pool)))
                        for iid,label,old,new,rule,score in repair["trace"]:
                            index=pool_index[iid]
                            self.assertIn(index,remaining)
                            self.assertEqual(int(y[iid]),label)
                            self.assertEqual(int(current.sum()),old)
                            if rule=="max_marginal_support_coverage":
                                gains=np.count_nonzero(near & (~current)[None,:],axis=1)
                                self.assertEqual(int(gains[index]),max(int(gains[j]) for j in remaining))
                                self.assertEqual(int(gains[index]),score)
                            current |= near[index]
                            remaining.remove(index)
                            self.assertEqual(int(current.sum()),new)
                        self.assertEqual(int(current.sum()),repair["supported_after"])

    def test_frozen_certificate_and_aggregate_accounting(self):
        self.assertEqual(hashlib.sha256((ROOT/"discovery_learning.py").read_bytes()).hexdigest(),
                         self.cert["script_sha256"])
        for ds in self.cert["datasets"].values():
            for m in METHODS:
                for p in POLICIES:
                    rows=[]
                    for f in ds["folds"]:
                        r=f["methods"][m]; rec=r["evaluation"][p]
                        self.assertEqual(len(f["test"]),rec["total"])
                        self.assertEqual(rec["total"],rec["correct"]+rec["wrong"]+rec["abstain"])
                        self.assertLessEqual(rec["queries"],rec["total"]*len(f["features"]))
                        c=max(r["calibration"],key=lambda a:(a["correct"]-2*a["wrong"],
                              a["correct"],-a["wrong"],-a["radius"]))
                        self.assertEqual(c["radius"],r["radius"])
                        rows.append(rec)
                    for key in ("total","correct","wrong","abstain","queries"):
                        self.assertEqual(sum(r[key] for r in rows),ds["aggregate"][m]["evaluation"][p][key])

    def test_hamming_ball_overlap_and_budget_updates(self):
        words=list(itertools.product(range(3),repeat=3))
        for a,b in itertools.product(words,repeat=2):
            distance=sum(x!=y for x,y in zip(a,b))
            for ra,rb in itertools.product(range(4),repeat=2):
                actual=any(sum(x!=y for x,y in zip(a,w))<=ra and
                           sum(x!=y for x,y in zip(b,w))<=rb for w in words)
                self.assertEqual(actual,distance<=ra+rb)
        a=(0,1,2);w=(2,1,0)
        for order in itertools.permutations(range(3)):
            left=2
            for p in order:left-=int(a[p]!=w[p])
            self.assertEqual(0,left)

    def test_feature_oracle_and_conflicting_support(self):
        class Guard:
            def __init__(self,v):self.v=v;self.used=[]
            def __len__(self):return len(self.v)
            def __getitem__(self,p):
                if p in self.used:raise AssertionError("Repeated probe")
                self.used.append(p);return self.v[p]
        c=np.array([[0,0,0],[1,1,1]],dtype=int);y=np.array([0,1])
        for policy in ("guided","gini"):
            g=Guard([0,0,0]); label,trace,reason=infer(g,c,y,0,policy)
            self.assertEqual(0,label)
            self.assertEqual(g.used,[p for p,v in trace])
        x=np.array([0,0,0])
        self.assertEqual(0,full_support(x,c,y,0))
        self.assertEqual(-1,full_support(x,np.vstack([c,x]),np.array([0,1,1]),0))

if __name__=="__main__":unittest.main()
