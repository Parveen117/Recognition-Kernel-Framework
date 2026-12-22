"""WG-02: exact robust observation planning on finite rectangular carriers."""
from functools import cache
from itertools import combinations, product
from pathlib import Path
import argparse
import hashlib
import json
import random

SOURCE = "2c1751e576914fc85d40783b0bdcb141a0f14b75"
SEED = 20261223

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))

def case(name, rows, targets, costs, history=()):
    return dict(name=name, rows=rows, targets=targets, costs=costs,
                history=[list(pair) for pair in history])

def prepare(model):
    rows, targets, costs = model["rows"], model["targets"], model["costs"]
    probes = tuple(sorted(costs))
    if not rows or len(rows) != len(targets) or not probes or any(
        type(costs[p]) is not int or costs[p] <= 0 for p in probes
    ):
        raise ValueError("Invalid carrier or costs")
    for row in rows:
        if set(row) != set(probes) or any(not isinstance(v, list) or not v or
            any(not isinstance(x, str) for x in v) or len(set(v)) != len(v)
            for v in row.values()):
            raise ValueError("Every readout must be a nonempty set of strings")
    support = [{p: frozenset(row[p]) for p in probes} for row in rows]
    ids, remaining = tuple(range(len(rows))), probes
    for p, value in model["history"]:
        if p not in remaining:
            raise ValueError("Unknown or repeated observation")
        ids = tuple(i for i in ids if value in support[i][p])
        remaining = tuple(q for q in remaining if q != p)
    return support, targets, costs, ids, remaining

def solve(model, mode="guided"):
    if mode not in ("guided", "baseline", "overlap_only"):
        raise ValueError("Unknown strategy")
    support, targets, costs, initial, remaining = prepare(model)
    stats = dict(states=0, splitting_alternatives=0, partition_memberships=0,
                 directional_checks=0, cover_states=0, cover_memberships=0,
                 forced_directional=0, forced_collective=0, fallback_states=0)
    root_reason = None
    def homogeneous(ids):
        return len({targets[i] for i in ids}) == 1
    def groups(ids,p,metric):
        out = {}
        for i in ids:
            for v in sorted(support[i][p]):
                stats[metric] += 1
                out.setdefault(v,[]).append(i)
        return {v:tuple(g) for v,g in sorted(out.items())}
    def impossible(ids, probes):
        return next(((i,j) for i,j in combinations(ids,2) if targets[i]!=targets[j]
                     and all(support[i][p] & support[j][p] for p in probes)),None)

    def result(status, cost=None, tree=None, obstruction=None):
        return dict(status=status,cost=cost,tree=tree,obstruction=obstruction,
                    root_reason=root_reason,stats=stats)
    if not initial:
        return result("inconsistent")
    obstruction = impossible(initial,remaining)
    if obstruction is not None:
        i,j = obstruction
        common = {p:min(support[i][p] & support[j][p]) for p in remaining}
        return result("irreducible",obstruction={"pair":[i,j],"common_trace":common})

    @cache
    def can_resolve_without(ids, probes):
        """Is SOME possible complete trace target-resolving without a probe?"""
        stats["cover_states"] += 1
        if homogeneous(ids):
            return True
        if not probes:
            return False
        p=probes[0]
        branches=groups(ids,p,"cover_memberships")
        return any(can_resolve_without(g,probes[1:]) for g in sorted(set(branches.values())))

    def single_witness(ids, probes, p, overlap=False):
        # For each x, find an opposing y covering all x readouts except p.
        # The overlap_only option deliberately implements an invalid rule for control.
        for i in ids:
            found=False
            for j in ids:
                if targets[i]==targets[j]:
                    continue
                if support[i][p] & support[j][p]:
                    continue
                passed=True
                for q in probes:
                    if q==p:
                        continue
                    stats["directional_checks"]+=1
                    if overlap:
                        ok=bool(support[i][q] & support[j][q])
                    else:
                        ok=support[i][q] <= support[j][q]
                    if not ok:
                        passed=False
                        break
                if passed:
                    found=True
                    break
            if not found:
                return False
        return True

    @cache
    def opt(ids, probes):
        nonlocal root_reason
        stats["states"] += 1
        if homogeneous(ids):
            return 0, {"target":targets[ids[0]]}
        choices=probes
        if mode!="baseline":
            for p in sorted(probes,key=lambda q:(costs[q],q)):
                other=tuple(q for q in probes if q!=p)
                if single_witness(ids,probes,p,mode=="overlap_only"):
                    reason="directional" if mode=="guided" else "overlap_only"
                elif mode=="guided" and not can_resolve_without(ids,other):
                    reason="collective"
                else:
                    continue
                choices=(p,)
                stats["forced_collective" if reason=="collective" else "forced_directional"]+=1
                if ids==initial and probes==remaining:
                    root_reason={"probe":p,"kind":reason}
                break
            else:
                stats["fallback_states"]+=1
        best=None
        for p in choices:
            parts=groups(ids,p,"partition_memberships")
            # Same pruning in both exact solvers. A full-population outcome
            # makes this first probe strictly dominated for minimax cost.
            if ids in parts.values():
                continue
            stats["splitting_alternatives"]+=1
            rest=tuple(q for q in probes if q!=p)
            sub={g:opt(g,rest) for g in sorted(set(parts.values()))}
            if any(v is None for v in sub.values()):
                continue
            value=costs[p]+max(v[0] for v in sub.values())
            node={"probe":p,"branches":{v:sub[g][1] for v,g in parts.items()}}
            if best is None or value<best[0]:
                best=value,node
        return best

    best=opt(initial,remaining)
    if best is None:
        if mode=="overlap_only":
            return result("invalid_pruned")
        raise AssertionError("Separable carrier must have a feasible tree")
    return result("resolved" if best[0]==0 else "planned",*best)

def replay(model, result):
    """Check ALL policy branches against the full candidate table, no solver."""
    s,t,c,initial,remaining=prepare(model)
    if result["tree"] is None:
        if result["status"]=="inconsistent":
            assert not initial
        else:
            w=result["obstruction"]
            i,j=w["pair"]
            assert i in initial and j in initial and t[i]!=t[j]
            assert set(w["common_trace"])==set(remaining)
            assert all(v in s[i][p] and v in s[j][p] for p,v in w["common_trace"].items())
        return 0
    def visit(ids,probes,node):
        if "target" in node:
            assert ids and all(t[i]==node["target"] for i in ids)
            return 0,1
        p=node["probe"]
        assert p in probes
        alphabet={v for i in ids for v in s[i][p]}
        assert set(node["branches"])==alphabet
        rest=tuple(q for q in probes if q!=p)
        children=[visit(tuple(i for i in ids if v in s[i][p]),rest,child)
                  for v,child in node["branches"].items()]
        return c[p]+max(x[0] for x in children),sum(x[1] for x in children)
    cost,leaves=visit(initial,remaining,result["tree"])
    assert cost==result["cost"]
    return leaves

def parity(n):
    names=[f"p{i}" for i in range(n)]
    rows=[{p:[str(b)+"a",str(b)+"b"] for p,b in zip(names,bits)}
          for bits in product((0,1),repeat=n)]
    return case(f"bounded-parity-{n}",rows,
                [str(sum(int(r[p][0][0]) for p in names)%2) for r in rows],
                {p:1+i%3 for i,p in enumerate(names)})

def overlap_counterexample():
    return case("overlap-is-not-compulsion",[
        {"p":["x"],"q":["hard","e0"],"r":["0"]},
        {"p":["x"],"q":["hard","e1"],"r":["1"]},
        {"p":["y"],"q":["e0"],"r":["0"]},
        {"p":["y"],"q":["e1"],"r":["1"]}],
        ["0","1","1","0"],{"p":2,"q":1,"r":3})

def discovery_trace(model, responses):
    """Replan after each acquired reading, preserving ordered history."""
    work={**model,"history":list(model["history"])}
    trace=[]
    for value in list(responses)+[None]:
        r=solve(work)
        _,targets,_,ids,_=prepare(work)
        next_probe=(r["tree"] or {}).get("probe")
        trace.append(dict(history=list(work["history"]),compatible=list(ids),
                          possible_targets=sorted({targets[i] for i in ids}),
                          status=r["status"],remaining_cost=r["cost"],next_probe=next_probe))
        if value is None:break
        if next_probe is None:raise ValueError("No additional observation licensed")
        work["history"]=work["history"]+[[next_probe,value]]
    return trace

def fixtures():
    return [parity(3),parity(5),parity(6),overlap_counterexample(),
        case("collective-cover",[
            {"p":["A"],"q":["0","1"]},{"p":["B"],"q":["0"]},{"p":["B"],"q":["1"]}],
            ["A","B","B"],{"p":3,"q":1}),
        case("ambiguous-erasure",[
            {"p":["0","?"],"q":["0a","0b"]},{"p":["1","?"],"q":["1a","1b"]}],
            ["A","B"],{"p":1,"q":3}),
        case("unresolvable-noisy",[
            {"p":["0","?"],"q":["x"]},{"p":["1","?"],"q":["x"]}],
            ["A","B"],{"p":1,"q":1}),
        case("unexpected-reading",[
            {"p":["0","?"],"q":["x"]},{"p":["1","?"],"q":["y"]}],
            ["A","B"],{"p":1,"q":1},[("p","invalid")]),
        case("learned-target",[
            {"p":["0","?"],"q":["x"]},{"p":["1","?"],"q":["y"]}],
            ["A","B"],{"p":1,"q":1},[("p","0")]),
        case("learned-ambiguity",[
            {"p":["0","?"],"q":["x"]},{"p":["1","?"],"q":["y"]}],
            ["A","B"],{"p":1,"q":1},[("p","?")]),
    ]

def generated(seed=SEED,n=96):
    rng=random.Random(seed)
    for i in range(n):
        names=[f"p{k}" for k in range(rng.randint(2,4))]
        targets=[str(rng.randrange(2)) for _ in range(rng.randint(3,7))]
        rows=[{p:sorted(rng.sample(["0","1","2"],rng.choice([1,1,2])))
               for p in names} for _ in targets]
        if i%3==0:
            for r,t in zip(rows,targets):
                r[names[-1]]=[t] if rng.randrange(2) else [t,t+"a"]
        costs={p:rng.randint(1,5) for p in names}
        hist=[(names[0],rng.choice(["0","1","2"]))] if i%4==0 else []
        yield case(f"generated-{i:03}",rows,targets,costs,hist)

def measure(m):
    b,g=solve(m,"baseline"),solve(m,"guided")
    assert (b["status"],b["cost"])==(g["status"],g["cost"]),m["name"]
    return dict(name=m["name"],input_sha256=hashlib.sha256(canonical(m).encode()).hexdigest(),
                worlds=len(m["rows"]),status=g["status"],cost=g["cost"],
                root_reason=g["root_reason"],obstruction=g["obstruction"],
                baseline=b["stats"],guided=g["stats"],
                replay_leaves=[replay(m,b),replay(m,g)])

def build():
    fixed=[measure(m) for m in fixtures()]
    gen=[measure(m) for m in generated()]
    totals={s:{k:sum(r[s][k] for r in gen) for k in gen[0][s]}
            for s in ("baseline","guided")}
    bad=solve(overlap_counterexample(),"overlap_only")
    assert bad["cost"]==5 and solve(overlap_counterexample())["cost"]==4
    traces=[discovery_trace(overlap_counterexample(),values)
            for values in (["hard","0"],["e0","x"],["out-of-model"])]
    assert [r["remaining_cost"] for r in traces[0]]==[4,3,0]
    assert [r["remaining_cost"] for r in traces[1]]==[4,2,0]
    assert traces[2][-1]["status"]=="inconsistent"
    return dict(overlap_negative_control=dict(invalid_rule_cost=bad["cost"],
                invalid_rule_first=bad["root_reason"],exact_cost=4),discovery_traces=traces,
                schema="robust-discovery/v1",source_commit=SOURCE,seed=SEED,
                script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                fixed=fixed,generated=gen,generated_totals=totals,
                matched_cases=len(fixed)+len(gen),
                statuses={k:sum(r["status"]==k for r in gen) for k in
                          ("planned","resolved","irreducible","inconsistent")})

def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",type=Path);g.add_argument("--verify",type=Path)
    a=p.parse_args()
    c=build();serial=json.dumps(c,indent=2,sort_keys=True)+"\n"
    if a.write:a.write.write_text(serial,encoding="utf-8")
    elif a.verify.read_text(encoding="utf-8")!=serial:raise SystemExit("FAIL: changed certificate")
    print("PASS",c["matched_cases"],"exact matched cases")
    for r in c["fixed"]:
        print(r["name"],r["status"],r["cost"],r["root_reason"],
              r["baseline"]["splitting_alternatives"],r["guided"]["splitting_alternatives"],
              r["guided"]["cover_states"])
    print(c["generated_totals"],c["statuses"])
if __name__=="__main__":
    main()
