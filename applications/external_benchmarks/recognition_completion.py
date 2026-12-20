"""Exact finite recognition completion: target separation, static and adaptive probes.

The caller declares a finite model, candidate observations and positive integer
costs. A reading is a value in the model, not authenticated external evidence.
No estimate is promoted when two compatible worlds have different targets.
"""
from functools import lru_cache
from itertools import combinations
import argparse
import hashlib
import json

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False).encode()).hexdigest()

def validate(worlds, costs, observed):
    if not 1 <= len(worlds) <= 256 or len(costs)>14: raise ValueError("finite search budget")
    if any(not isinstance(k,str) or not k or type(c) is not int or c<=0 for k,c in costs.items()):
        raise ValueError("probe costs must be positive integers")
    ids=[w["id"] for w in worlds]
    if any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):
        raise ValueError("duplicate or invalid world id")
    if set(observed)-set(costs): raise ValueError("undeclared observation")
    for w in worlds:
        if set(w["readings"])!=set(costs): raise ValueError("incomplete reading table")
        if not all(isinstance(v,str) for v in w["readings"].values()) or not isinstance(w["target"],str):
            raise ValueError("canonical string values required")
    if not all(isinstance(v,str) for v in observed.values()): raise ValueError("canonical observations required")

def solve(worlds, costs, observed):
    validate(worlds,costs,observed)
    by_id={w["id"]:w for w in worlds}
    ids=tuple(sorted(i for i,w in by_id.items() if all(w["readings"][p]==v for p,v in observed.items())))
    probes=tuple(sorted(set(costs)-set(observed)))
    def targets(c): return {by_id[i]["target"] for i in c}
    def partition(c,p):
        groups={}
        for i in c: groups.setdefault(by_id[i]["readings"][p],[]).append(i)
        return {v:tuple(g) for v,g in sorted(groups.items())}
    def collision(c, ps):
        seen={}
        for i in c:
            sig=tuple(by_id[i]["readings"][p] for p in ps)
            if sig in seen and by_id[seen[sig]]["target"] != by_id[i]["target"]:
                return [seen[sig],i]
            seen.setdefault(sig,i)
        return None
    def static(c):
        if collision(c,probes) is not None: return None
        best=None
        for k in range(len(probes)+1):
            for subset in combinations(probes,k):
                cost=sum(costs[p] for p in subset)
                if best is not None and (cost,subset)>=(best[0],best[1]): continue
                if collision(c,subset) is None: best=(cost,subset)
        return {"cost":best[0],"probes":list(best[1])}
    @lru_cache(None)
    def adaptive(c,ps):
        t=targets(c)
        if len(t)==1: return (0,{"target":next(iter(t))})
        if not ps: return None
        best=None
        for p in ps:
            groups=partition(c,p)
            if len(groups)<2: continue
            rest=tuple(q for q in ps if q!=p)
            branches={};budget=0;ok=True
            for value,child in groups.items():
                r=adaptive(child,rest)
                if r is None: ok=False;break
                budget=max(budget,r[0]);branches[value]=r[1]
            if not ok: continue
            candidate=(costs[p]+budget,p,{"probe":p,"branches":branches})
            if best is None or candidate[:2]<best[:2]: best=candidate
        return None if best is None else (best[0],best[2])
    ts=sorted(targets(ids))
    status="inconsistent_model" if not ts else "resolved" if len(ts)==1 else "unresolved"
    s=None;a=None;witness=None;irreducible=None
    if ids:
        witness=collision(ids,())
        irreducible=collision(ids,probes)
        s=static(ids)
        a=adaptive(ids,probes)
    record={"input_sha256":digest({"worlds":sorted(worlds,key=lambda w:w["id"]),"costs":costs,"observed":observed}),
            "compatible_worlds":list(ids),"possible_targets":ts,"status":status,
            "ambiguity_witness":witness,"irreducible_witness":irreducible,
            "minimum_static":s,"minimum_adaptive":None if a is None else {"worst_case_cost":a[0],"tree":a[1]}}
    return dict(record,certificate_sha256=digest(record))

def verify(worlds,costs,observed,certificate):
    """Separate budget-feasibility and plan traversal checks, no use of solve()."""
    try:
        validate(worlds,costs,observed)
        expected={"input_sha256","compatible_worlds","possible_targets","status","ambiguity_witness","irreducible_witness","minimum_static","minimum_adaptive","certificate_sha256"}
        if set(certificate)!=expected:return False
        proof={k:v for k,v in certificate.items() if k!="certificate_sha256"}
        if digest(proof)!=certificate["certificate_sha256"]:return False
        if proof["input_sha256"]!=digest({"worlds":sorted(worlds,key=lambda w:w["id"]),"costs":costs,"observed":observed}):return False
        compatible=tuple(w for w in sorted(worlds,key=lambda w:w["id"]) if all(w["readings"][p]==v for p,v in observed.items()))
        ps=frozenset(costs)-frozenset(observed)
        ts=sorted({w["target"] for w in compatible})
        status="inconsistent_model" if not ts else "resolved" if len(ts)==1 else "unresolved"
        if (proof["compatible_worlds"],proof["possible_targets"],proof["status"])!=([w["id"] for w in compatible],ts,status):return False
        s,a=proof["minimum_static"],proof["minimum_adaptive"]
        def separating(rows,keys):
            return all(x["target"]==y["target"] or any(x["readings"][p]!=y["readings"][p] for p in keys) for x,y in combinations(rows,2))
        def valid_witness(w,keys):
            if not isinstance(w,list) or len(w)!=2:return False
            lookup={r["id"]:r for r in compatible}
            x,y=(lookup.get(i) for i in w)
            return x is not None and y is not None and x["target"]!=y["target"] and all(x["readings"][p]==y["readings"][p] for p in keys)
        if len(ts)>1:
            if not valid_witness(proof["ambiguity_witness"],()):return False
        elif proof["ambiguity_witness"] is not None:return False
        if not compatible:
            return s is None and a is None and proof["irreducible_witness"] is None
        if not separating(compatible,ps):
            return s is None and a is None and valid_witness(proof["irreducible_witness"],ps)
        if proof["irreducible_witness"] is not None or s is None or a is None:return False
        keys=s["probes"]
        if len(keys)!=len(set(keys)) or not set(keys)<=ps or sum(costs[p] for p in keys)!=s["cost"] or not separating(compatible,keys):return False
        for k in range(len(ps)+1):
            for q in combinations(sorted(ps),k):
                if sum(costs[p] for p in q)<s["cost"] and separating(compatible,q):return False
        def partition(rows,p):
            return {v:tuple(w for w in rows if w["readings"][p]==v) for v in {w["readings"][p] for w in rows}}
        def traverse(rows,available,tree):
            if "target" in tree:
                if set(tree)!={"target"} or {w["target"] for w in rows}!={tree["target"]}:raise ValueError("bad leaf")
                return 0
            if set(tree)!={"probe","branches"}:raise ValueError("bad node")
            p=tree["probe"]
            if p not in available:raise ValueError("unavailable probe")
            groups=partition(rows,p)
            if len(groups)<=1 or set(groups)!=set(tree["branches"]):raise ValueError("bad partition")
            return costs[p]+max(traverse(g,available-{p},tree["branches"][v]) for v,g in groups.items())
        if traverse(compatible,ps,a["tree"])!=a["worst_case_cost"]:return False
        # independent feasibility search for a strictly cheaper integer-cost policy
        by_id={w["id"]:w for w in compatible}
        @lru_cache(None)
        def feasible(ids,available,budget):
            rows=tuple(by_id[i] for i in ids)
            if len({w["target"] for w in rows})==1:return budget>=0
            if budget<=0:return False
            for p in available:
                if costs[p]>budget:continue
                groups=partition(rows,p)
                if len(groups)>1 and all(feasible(tuple(w["id"] for w in g),available-{p},budget-costs[p]) for g in groups.values()):return True
            return False
        return not feasible(tuple(by_id),ps,a["worst_case_cost"]-1)
    except (KeyError,TypeError,ValueError,AttributeError):
        return False

def scenarios():
    # Invented question-review fixture; probe costs are abstract integer units.
    worlds=[{"id":f"{route}-{target}","target":target,"readings":{
        "cooccurrence":"yes","route":route,"review_A":target if route=="A" else "not-applicable",
        "review_B":target if route=="B" else "not-applicable"}}
        for route in ("A","B") for target in ("supported","refuted")]
    # Exact one-qubit probabilities (not individual measurement outcomes).
    q=[{"id":"plus","target":"1","readings":{"Z_p0":"1/2","X_plus_probability":"1","repeat_Z":"1/2"}},
       {"id":"minus","target":"0","readings":{"Z_p0":"1/2","X_plus_probability":"0","repeat_Z":"1/2"}}]
    return {
      "question_review":(worlds,{"cooccurrence":1,"route":1,"review_A":2,"review_B":2},{"cooccurrence":"yes"}),
      "quantum_distribution":(q,{"Z_p0":1,"X_plus_probability":1,"repeat_Z":1},{"Z_p0":"1/2"}),
      "quantum_Z_only":( [{"id":w["id"],"target":w["target"],"readings":{"Z_p0":w["readings"]["Z_p0"],"repeat_Z":w["readings"]["repeat_Z"]}} for w in q],{"Z_p0":1,"repeat_Z":1},{"Z_p0":"1/2"})
    }

def demo():
    out={}
    for name,(w,c,e) in scenarios().items():
        result=solve(w,c,e)
        assert verify(w,c,e,result), name
        out[name]={"worlds":w,"costs":c,"observed":e,"certificate":result,"verified":True}
    return out

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--json",action="store_true");args=parser.parse_args()
    out=demo()
    if args.json:print(json.dumps(out,indent=2,sort_keys=True))
    else:
        for name,r in out.items():
            c=r["certificate"];print(name,c["status"],"static",c["minimum_static"],"adaptive",c["minimum_adaptive"],"witness",c["ambiguity_witness"],"verified",r["verified"])
