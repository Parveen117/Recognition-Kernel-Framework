"""Independent decision-budget, complete trace and zero-specialization checks."""
from functools import cache
from itertools import product
from pathlib import Path
import json
import unittest

from robust_discovery import (prepare, solve, fixtures, generated, case, build,
                              discovery_trace, overlap_counterexample)
from witness_guided_planning import cases as exact_cases, solve as exact_solve

def feasible(model,budget):
    support,targets,costs,initial,remaining=prepare(model)
    if not initial:return False
    @cache
    def check(ids,probes,left):
        if len({targets[i] for i in ids})==1:return True
        if left<=0:return False
        for p in probes:
            if costs[p]>left:continue
            children={frozenset(i for i in ids if v in support[i][p])
                      for v in {v for i in ids for v in support[i][p]}}
            if all(check(g,probes-{p},left-costs[p]) for g in children):
                return True
        return False
    return check(frozenset(initial),frozenset(remaining),budget)

def trace_compulsory(model,p):
    """Exhaustive complete readout language; no directional or search shortcut."""
    s,t,c,ids,probes=prepare(model)
    remaining=tuple(q for q in probes if q!=p)
    labels={}
    for i in ids:
        for vector in product(*(sorted(s[i][q]) for q in remaining)):
            labels.setdefault(vector,set()).add(t[i])
    return bool(labels) and all(len(y)>1 for y in labels.values())

class RobustDiscoveryTests(unittest.TestCase):
    def test_all_robust_costs_and_exact_root_compulsions(self):
        for m in fixtures()+list(generated()):
            with self.subTest(name=m["name"]):
                r=solve(m)
                if r["cost"] is None:
                    self.assertFalse(feasible(m,sum(m["costs"].values())))
                    continue
                self.assertTrue(feasible(m,r["cost"]))
                if r["cost"]>0:
                    self.assertFalse(feasible(m,r["cost"]-1))
                    *_,remaining=prepare(m)
                    compulsory=[p for p in remaining if trace_compulsory(m,p)]
                    chosen=min(compulsory,key=lambda p:(m["costs"][p],p)) if compulsory else None
                    self.assertEqual(chosen,(r["root_reason"] or {}).get("probe"))

    def test_zero_uncertainty_recovers_WG01(self):
        fixed,gen=exact_cases()
        for old in fixed+gen:
            with self.subTest(name=old["name"]):
                m=case(old["name"],[{p:[v] for p,v in row.items()} for row in old["readings"]],
                       old["targets"],old["costs"],list(old["observed"].items()))
                a=exact_solve(old,True); b=solve(m)
                self.assertEqual((a["status"],a["cost"]),(b["status"],b["cost"]))
                expected=min(a["root_forced"],key=lambda p:(m["costs"][p],p)) if a["root_forced"] else None
                self.assertEqual(expected,(b["root_reason"] or {}).get("probe"))

    def test_overlap_is_not_compulsion_and_collective_is(self):
        m=overlap_counterexample()
        self.assertEqual(5,solve(m,"overlap_only")["cost"])
        self.assertEqual(4,solve(m)["cost"])
        self.assertIsNone(solve(m)["root_reason"])
        collective=next(m for m in fixtures() if m["name"]=="collective-cover")
        self.assertEqual({"probe":"p","kind":"collective"},solve(collective)["root_reason"])

    def test_online_updates_and_out_of_model(self):
        m=overlap_counterexample()
        trace=discovery_trace(m,["hard","0"])
        self.assertEqual([4,2,1],[len(r["compatible"]) for r in trace])
        self.assertEqual([4,3,0],[r["remaining_cost"] for r in trace])
        self.assertEqual(["0"],trace[-1]["possible_targets"])
        self.assertEqual("inconsistent",discovery_trace(m,["unknown"])[-1]["status"])

    def test_exact_certificate_and_mutation(self):
        stored=json.loads(Path(__file__).with_name("robust_discovery_certificate.json").read_text())
        self.assertEqual(stored,build())
        stored["overlap_negative_control"]["exact_cost"]=5
        self.assertNotEqual(stored,build())

if __name__=="__main__":
    unittest.main()
