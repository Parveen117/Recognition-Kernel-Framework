"""Reference relational computing controller over finite declared models.

The controller separates candidate-generation, named readouts, observation
authority, budget, planning, scoped commitment and replay. Sources are
allowlisted declarations; identity/authenticity and model adequacy are
external obligations. No hidden fixture identifier enters the planner.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import json
from recognition_completion import digest, validate, solve, verify, scenarios

TASK_SCHEMA="relational-computing-task-v1"
RECEIPT_SCHEMA="relational-computing-receipt-v1"
TASK_KEYS={"schema","id","target","evidence_class","worlds","costs","authorities","budget"}
EVENT_KEYS={"seq","previous","probe","source","possible_values","event_sha256"}

def task_check(task):
    if set(task)!=TASK_KEYS or task["schema"]!=TASK_SCHEMA: raise ValueError("task schema")
    if any(not isinstance(task[k],str) or not task[k] for k in ("id","target","evidence_class")):raise ValueError("task identity")
    validate(task["worlds"],task["costs"],{})
    if type(task["budget"]) is not int or not 0<=task["budget"]<=10000:raise ValueError("budget")
    if set(task["authorities"])!=set(task["costs"]):raise ValueError("probe authorization")
    for allowed in task["authorities"].values():
        if not isinstance(allowed,list) or not allowed or any(not isinstance(s,str) or not s for s in allowed) or len(set(allowed))!=len(allowed):
            raise ValueError("authority allowlist")

def task_hash(task):
    task_check(task)
    return digest(task)

def genesis(task):
    return digest({"task_sha256":task_hash(task),"events":[]})

def check_event(task,event,seq,head):
    if set(event)!=EVENT_KEYS:raise ValueError("event schema")
    if type(event["seq"]) is not int or event["seq"]!=seq or event["previous"]!=head:raise ValueError("event chain")
    p=event["probe"]
    if p not in task["costs"] or event["source"] not in task["authorities"][p]:raise ValueError("unauthorized observation")
    values=event["possible_values"]
    if not isinstance(values,list) or not values or any(not isinstance(v,str) for v in values) or values!=sorted(set(values)):
        raise ValueError("canonical nonempty possible values required")
    if digest({k:v for k,v in event.items() if k!="event_sha256"})!=event["event_sha256"]:
        raise ValueError("event changed")

def scan(task,events):
    head=genesis(task);spent=0;constraints={}
    for seq,event in enumerate(events,1):
        check_event(task,event,seq,head)
        p=event["probe"];values=set(event["possible_values"])
        spent+=task["costs"][p]
        if spent>task["budget"]:raise ValueError("budget exceeded")
        constraints[p]=values if p not in constraints else constraints[p]&values
        head=event["event_sha256"]
    compatible=[w for w in task["worlds"] if all(w["readings"][p] in v for p,v in constraints.items())]
    return head,spent,constraints,compatible

def evaluate(task,events):
    head,spent,constraints,compatible=scan(task,events)
    targets=sorted({w["target"] for w in compatible});remaining=task["budget"]-spent
    out=dict(task_sha256=task_hash(task),evidence_class=task["evidence_class"],commitment_scope="DECLARED_MODEL_ONLY",head=head,spent=spent,remaining=remaining,
             compatible_worlds=sorted(w["id"] for w in compatible),possible_targets=targets,
             constraints={p:sorted(v) for p,v in sorted(constraints.items())},target_value=None,
             next_probe=None,completion=None)
    if not targets:
        out["status"]="model_inconsistent";return out
    if len(targets)==1:
        out.update(status="resolved_scoped",target_value=targets[0]);return out
    exact={p:next(iter(v)) for p,v in constraints.items() if len(v)==1}
    plan=solve(compatible,task["costs"],exact)
    if not verify(compatible,task["costs"],exact,plan):raise RuntimeError("completion certificate invalid")
    out["completion"]=plan
    if plan["minimum_adaptive"] is None:
        out["status"]="irreducible";return out
    if plan["minimum_adaptive"]["worst_case_cost"]>remaining:
        out["status"]="budget_insufficient";return out
    out.update(status="need_observation",next_probe=plan["minimum_adaptive"]["tree"]["probe"])
    return out

def append(task,events,probe,source,possible_values,expected_head):
    """Return a new chain. External persistence must perform non-racy compare-and-swap."""
    head,spent,_,_=scan(task,events)
    if expected_head!=head:raise ValueError("stale observation lease")
    if not isinstance(possible_values,(list,tuple,set)) or not possible_values or any(not isinstance(v,str) for v in possible_values):
        raise ValueError("invalid possible value set")
    event={"seq":len(events)+1,"previous":head,"probe":probe,"source":source,"possible_values":sorted(set(possible_values))}
    event["event_sha256"]=digest(event)
    check_event(task,event,len(events)+1,head)
    if spent+task["costs"][probe]>task["budget"]:raise ValueError("budget exceeded")
    return [*deepcopy(events),event]

def receipt(task,events):
    body={"schema":RECEIPT_SCHEMA,"task_sha256":task_hash(task),"events":deepcopy(events),"result":evaluate(task,events)}
    return dict(body,receipt_sha256=digest(body))

def replay(task,r,source_replay=None):
    """Structure/model replay; optional callback verifies every declared source reading.

    The callback accepts the event and must return exactly the declared
    outcome set. Without it, this is NOT independent source verification.
    """
    try:
        if set(r)!={"schema","task_sha256","events","result","receipt_sha256"} or r["schema"]!=RECEIPT_SCHEMA:return False
        if r["task_sha256"]!=task_hash(task):return False
        if r["receipt_sha256"]!=digest({k:v for k,v in r.items() if k!="receipt_sha256"}):return False
        if r["result"]!=evaluate(task,r["events"]):return False
        if source_replay is not None:
            for e in r["events"]:
                actual=source_replay(e)
                if not isinstance(actual,(list,tuple,set)) or sorted(set(actual))!=e["possible_values"]:return False
        return True
    except (KeyError,TypeError,ValueError,RuntimeError,AttributeError):
        return False

def make_task(id_,target,worlds,costs,budget,evidence_class="SYNTHETIC_TABLE"):
    return {"schema":TASK_SCHEMA,"id":id_,"target":target,"worlds":deepcopy(worlds),"costs":dict(costs),
            "authorities":{p:["declared_fixture"] for p in costs},"budget":budget,"evidence_class":evidence_class}

def execute_fixture(task,fixture):
    """Backend supplies only the requested reading, never the target or world ID."""
    events=[]
    while True:
        decision=evaluate(task,events)
        if decision["status"]!="need_observation":break
        p=decision["next_probe"]
        events=append(task,events,p,"declared_fixture",[fixture["readings"][p]],decision["head"])
    r=receipt(task,events)
    if not replay(task,r,lambda e:[fixture["readings"][e["probe"]]]):raise RuntimeError("fixture replay failed")
    return r

def majority_fixture(n=5):
    from itertools import product
    worlds=[]
    for bits in product((0,1),repeat=n):
        worlds.append({"id":"".join(map(str,bits)),"target":str(int(sum(bits)>n//2)),
                       "readings":{f"b{i}":str(x) for i,x in enumerate(bits)}})
    return make_task(f"majority-{n}","majority bit",worlds,{f"b{i}":1 for i in range(n)},n)

def conventional_majority(bits):
    """Standard exact short-circuit algorithm; same readout oracle/cost."""
    counts=[0,0];threshold=len(bits)//2+1
    for i,b in enumerate(bits):
        counts[int(b)]+=1
        if counts[int(b)]==threshold:return str(b),i+1
    raise AssertionError("odd bit count expected")

def benchmark():
    task=majority_fixture();rows=[]
    for w in task["worlds"]:
        r=execute_fixture(task,w)
        pred=r["result"]["target_value"]
        baseline,n=conventional_majority(w["id"])
        rows.append(dict(id=w["id"],target=w["target"],controller=pred,conventional=baseline,
                         spent=r["result"]["spent"],optimized_conventional_cost=n,full_scan_cost=len(w["id"]),
                         receipt_sha256=r["receipt_sha256"]))
    # Exact retained uncertainty and out-of-family cases in one separate task.
    w,c,initial=scenarios()["quantum_distribution"]
    q=make_task("phase-distribution","future p(0) after H",w,c,4,"IDEAL_DECLARED_QUANTUM_DISTRIBUTIONS")
    chain=append(q,[],"Z_p0","declared_fixture",["1/2"],genesis(q))
    uncertain=append(q,chain,"X_plus_probability","declared_fixture",["0","1"],evaluate(q,chain)["head"])
    final=append(q,uncertain,"X_plus_probability","declared_fixture",["1"],evaluate(q,uncertain)["head"])
    inconsistent=append(q,final,"X_plus_probability","declared_fixture",["0"],evaluate(q,final)["head"])
    example={name:receipt(q,events) for name,events in (("initial",chain),("uncertain",uncertain),("resolved",final),("conflicting",inconsistent))}
    return {"evidence_class":"EXACT_SYNTHETIC_COMPUTATION","classical_majority":{"worlds":len(rows),
        "all_controller_correct":all(x["controller"]==x["target"] for x in rows),
        "all_optimized_conventional_correct":all(x["conventional"]==x["target"] for x in rows),
        "relational_total_cost":sum(x["spent"] for x in rows),
        "optimized_conventional_total_cost":sum(x["optimized_conventional_cost"] for x in rows),
        "full_scan_total_cost":sum(x["full_scan_cost"] for x in rows),
        "rows":rows,"receipt_trace_sha256":digest(rows)},
        "quantum_model_control_task":q,"quantum_model_receipts":example}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--json",action="store_true");p.add_argument("--verify");a=p.parse_args();b=benchmark()
    if a.verify:
        from pathlib import Path
        ok=json.loads(Path(a.verify).read_text())==json.loads(json.dumps(b))
        print("PASS" if ok else "FAIL");raise SystemExit(0 if ok else 1)
    if a.json:print(json.dumps(b,indent=2,sort_keys=True))
    else:
        c=b["classical_majority"]
        print("Exact majority benchmark:",{k:v for k,v in c.items() if k!="rows"})
        for name,r in b["quantum_model_receipts"].items():
            print(name,r["result"]["status"],r["result"]["possible_targets"],"cost",r["result"]["spent"])
