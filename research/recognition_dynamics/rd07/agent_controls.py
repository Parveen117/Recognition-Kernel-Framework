"""RD-07 exact independent finite access/intervention controls.

No floating point. Model states and interventions are admitted data,
not generated from passive expressions and not inferred from observations.
A resettable word bank is distinguished from one irreversible trajectory.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
from collections import deque
from pathlib import Path
import sys

assert sys.version_info[:2] == (3, 12)
OUT = Path(__file__).with_name("agent_result.json")


def normalize(keys):
    labels = {}
    return tuple(labels.setdefault(k, len(labels)) for k in keys)


def refine(access, acts, part):
    """Refine current partition by all one-action pullbacks."""
    return normalize(tuple([access[x], *(part[a[x]] for a in acts)])
                     for x in range(len(access)))


def chain(access, acts):
    current = normalize(access)
    out = [current]
    while True:
        nxt = refine(access, acts, current)
        if nxt == current:
            return tuple(out)
        assert len(set(nxt)) > len(set(current))
        assert all(nxt[i] != nxt[j] or current[i] == current[j]
                   for i in range(len(access)) for j in range(len(access)))
        out.append(nxt)
        current = nxt


def explicit_word_bank(access, acts, k):
    words = [w for h in range(k + 1)
             for w in itertools.product(range(len(acts)), repeat=h)]
    def response(x, w):
        for a in w:
            x = acts[a][x]
        return access[x]
    return normalize(tuple(response(x, w) for w in words)
                     for x in range(len(access)))


def pair_distance(access, acts, x, y):
    """Shortest distinguishing word, or None by finite pair graph."""
    q = deque([(x, y, 0)])
    seen = {(x, y)}
    while q:
        u, v, d = q.popleft()
        if access[u] != access[v]:
            return d
        for a in acts:
            p = a[u], a[v]
            if p not in seen:
                seen.add(p)
                q.append((*p, d + 1))
    return None


def target_depth(parts, target):
    return next((k for k, p in enumerate(parts)
                 if all(p[i] != p[j] or target[i] == target[j]
                        for i in range(len(p)) for j in range(len(p)))), None)


def initial_beliefs(access, originals):
    """Free initial read: group persistent original identities and states."""
    d = {}
    for i, x in enumerate(originals):
        d.setdefault(access[x], []).append((i, x))
    return tuple(tuple(b) for _, b in sorted(d.items()))


def successor(access, act, belief):
    groups = {}
    for i, x in belief:
        y = act[x]
        groups.setdefault(access[y], []).append((i, y))
    return tuple(tuple(b) for _, b in sorted(groups.items()))


def active_depth(access, acts, originals, target):
    """
    Exact minimum worst-case additional interventions with free initial read.
    Identity i stays persistent even if current states merge.
    Enumerate reachable beliefs, then solve least fixed point by rounds.
    None means impossible with these actions, not just beyond a depth cap.
    """
    roots = initial_beliefs(access, originals)
    graph = {}
    q = deque(roots)
    seen = set(roots)
    while q:
        b = q.popleft()
        nxt = tuple(successor(access, a, b) for a in acts)
        graph[b] = nxt
        for branches in nxt:
            for child in branches:
                if child not in seen:
                    seen.add(child)
                    q.append(child)
    value = {b: 0 for b in graph
             if len({target[i] for i, _ in b}) <= 1}
    k = 0
    while True:
        new = {b: k + 1 for b, nxt in graph.items() if b not in value
               and any(all(c in value for c in branches)
                       for branches in nxt)}
        if not new:
            break
        value.update(new)
        k += 1
    # Independent Bellman check, including irrecoverable fixed point.
    for b, nxt in graph.items():
        if b in value:
            if value[b]:
                wins = [1 + max(value[c] for c in br) for br in nxt
                        if all(c in value for c in br)]
                assert min(wins) == value[b]
        else:
            assert all(any(c not in value for c in br) for br in nxt)
    depths = [value.get(b) for b in roots]
    return None if None in depths else max(depths), len(graph)


def exhaustive():
    n = 3
    states = tuple(range(n))
    transforms = tuple(itertools.product(states, repeat=n))
    access_maps = tuple(itertools.product((0, 1), repeat=n))
    checks = {"access_action_tables": 0, "partition_depth_checks": 0,
              "pair_depth_checks": 0, "target_cases": 0,
              "passive_expression_controls": 0,
              "initial_blind_eventually_word_bank": 0,
              "target_word_bank_and_active_impossible": 0,
              "target_word_bank_depth_strict_lower_than_active": 0,
              "active_reachable_beliefs_total": 0,
              "factor_through_action_tables": 0}
    closure_hist = {}
    for access in access_maps:
        # All binary descendants of base readout, including constants.
        for f in itertools.product((0, 1), repeat=2):
            descendant = tuple(f[c] for c in access)
            assert all(access[i] != access[j] or descendant[i] == descendant[j]
                       for i in states for j in states)
            checks["passive_expression_controls"] += 1
        for a,b in itertools.product(transforms, repeat=2):
            acts = (a,b)
            parts = chain(access, acts)
            checks["access_action_tables"] += 1
            assert len(parts) - 1 <= n - len(set(access))
            closure_hist[str(len(parts)-1)] = closure_hist.get(str(len(parts)-1),0)+1
            for k,p in enumerate(parts):
                assert explicit_word_bank(access, acts, k) == p
                checks["partition_depth_checks"] += 1
            assert explicit_word_bank(access, acts, len(parts)) == parts[-1]
            fac = all(access[i] != access[j] or access[t[i]] == access[t[j]]
                      for i in states for j in states for t in acts)
            assert fac == (len(parts) == 1)
            checks["factor_through_action_tables"] += int(fac)
            d = {(i,j): pair_distance(access, acts, i, j)
                 for i,j in itertools.combinations(states,2)}
            for (i,j),v in d.items():
                found = next((k for k,p in enumerate(parts) if p[i]!=p[j]),None)
                assert v == found
                checks["pair_depth_checks"] += 1
            for target in access_maps:
                bank = target_depth(parts,target)
                cross = [v for (i,j),v in d.items() if target[i]!=target[j]]
                derived = None if None in cross else max(cross,default=0)
                assert bank == derived
                active, reachable = active_depth(access, acts, states, target)
                checks["target_cases"] += 1
                checks["active_reachable_beliefs_total"] += reachable
                if bank is not None and bank > 0:
                    checks["initial_blind_eventually_word_bank"] += 1
                if active is not None:
                    assert bank is not None and bank <= active
                if bank is not None and active is None:
                    checks["target_word_bank_and_active_impossible"] +=1
                if bank is not None and active is not None and bank < active:
                    checks["target_word_bank_depth_strict_lower_than_active"] +=1
    return checks, closure_hist


def witnesses():
    # Original world index = binary pair (u,v). XOR acts using hidden v.
    access = (0,0,1,1)
    target = (0,1,0,1)
    xor = (0,3,2,1)
    respects_access = (2,3,0,1)
    parts = chain(access, (xor,))
    assert parts == ((0,0,1,1),(0,1,2,3))
    assert target_depth(parts,target) == 1
    assert active_depth(access,(xor,),tuple(range(4)),target)[0] == 1
    passive = chain(access,(respects_access,))
    assert target_depth(passive,target) is None
    assert active_depth(access,(respects_access,),tuple(range(4)),target)[0] is None
    # Early target closure despite full original world ambiguity.
    assert target_depth(parts,access) == 0
    # No first-action split, but current-state transformation is useful.
    delay_access=(0,0,0,1)
    delay_act=(0,2,3,3)
    delay_originals=(0,1)
    delay_targets=(0,1)
    assert successor(delay_access,delay_act,((0,0),(1,1))) == (((0,0),(1,2)),)
    delayed, nodes = active_depth(delay_access,(delay_act,),delay_originals,delay_targets)
    assert delayed == 2
    # All initial states share C=0. First action reads one bit and erases
    # remaining current-state details into absorbing sinks (states 4,5).
    access=(0,0,0,0,0,1)
    a=(4,4,5,5,4,5)
    b=(4,5,4,5,4,5)
    origins=(0,1,2,3)
    targets=(0,1,2,3)
    resettable_bank=explicit_word_bank(access,(a,b),1)
    assert len(set(resettable_bank[i] for i in origins)) == 4
    active,n2=active_depth(access,(a,b),origins,targets)
    assert active is None
    return {"hidden_xor_target_depth":1,
            "passive_factoring_target_depth":None,
            "target_already_constant_on_initial_fibres_depth":0,
            "nonshrinking_intervention_then_split_active_depth":delayed,
            "delay_reachable_beliefs":nodes,
            "irreversible_bit_read_resettable_word_bank_depth":1,
            "irreversible_bit_read_resettable_bank_size":2,
            "irreversible_bit_read_single_run_active_depth":active,
            "irreversible_reachable_beliefs":n2,
            "scope":"admitted examples, not claims about learned/model-world access"}


def run():
    counts, hist=exhaustive()
    return {"status":"PASS","runtime":"Python 3.12 stdlib exact finite enumeration",
            "counts":counts, "observational_closure_depth_histogram":hist,
            "explicit_witnesses":witnesses(),
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope":"finite deterministic worlds; noiseless exact access labels; "
            "word-bank needs same persistent original state per word; "
            "single-run alternatives use no unstated reset"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument("--write",action="store_true")
    a.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=json.dumps(run(),indent=2,sort_keys=True)+"\n"
    if args.write: OUT.write_text(data)
    else: assert OUT.read_text()==data,"replay mismatch"
    print(data,end="")
