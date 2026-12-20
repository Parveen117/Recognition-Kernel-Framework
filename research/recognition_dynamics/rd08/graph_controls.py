#!/usr/bin/env python3
"""Exact RD08 directed shear synthesis and EMK algebra/word controls.

The complete 4-vertex sweep uses all 2**12 loopless directed graphs.
Graph distance is compared to a separate exact row-span filtration of
the *actual* signed unit shear readouts.  The latter is the span of
all word readout rows of length <= depth, not unrestricted permission
to actuate a linear combination of word matrices.  A nonzero target
coordinate anywhere in that span certifies that some underlying word
has a nonzero target coordinate.

Only declared signed shear gates are executable in the model.
The independent graph paths are used to construct explicit primitive
words; no hidden state, numerical approximation, or reset is used to
evaluate a shear word.  All returned result content is deterministic.
"""
from __future__ import annotations

import argparse
from collections import Counter, deque
from fractions import Fraction as Q
from itertools import permutations, product
import json
import sys
from pathlib import Path

if sys.version_info[:2] != (3, 12):
    raise RuntimeError("Python 3.12 required")


def ident(n):
    return tuple(tuple(int(i == j) for j in range(n)) for i in range(n))


def mm(a,b):
    return tuple(tuple(sum(x*y for x,y in zip(row,col)) for col in zip(*b)) for row in a)


def trans(a):
    return tuple(zip(*a))


def madd(a,b):
    return tuple(tuple(x+y for x,y in zip(ra,rb)) for ra,rb in zip(a,b))


def mscale(t,a):
    return tuple(tuple(t*x for x in row) for row in a)


def unit(n,v,u):
    return tuple(tuple(int(i == v and j == u) for j in range(n)) for i in range(n))


def add_basis(basis, row):
    """Exact reduced echelon update; no floating point or graph hints."""
    w = [Q(x) for x in row]
    for pivot, base in sorted(basis.items()):
        c = w[pivot]
        if c:
            w = [x-c*y for x,y in zip(w,base)]
    pivot = next((j for j,x in enumerate(w) if x), None)
    if pivot is None:
        return False
    c = w[pivot]
    w = tuple(x/c for x in w)
    for j, old in list(basis.items()):
        c = old[pivot]
        if c:
            basis[j] = tuple(x-c*y for x,y in zip(old,w))
    basis[pivot] = w
    return True


def shear_row(r, u, v, t=1):
    # r (I + t E_{v,u}); exact row product.
    w = list(r)
    w[u] += t * r[v]
    return tuple(w)


def row_depths(n, edges, r):
    """Word-span closure by successive right multiplication, independently of BFS."""
    base = {}
    row0 = tuple(int(j == r) for j in range(n))
    add_basis(base,row0)
    at = [0 if j == r else None for j in range(n)]
    rounds = 0
    while True:
        old = tuple(base.values())
        # Positive generators also span negative-generator descendants:
        # row * S(-1) = 2 row - row * S(+1).  Check both directly.
        new = []
        for row in old:
            for u,v in edges:
                plus = shear_row(row,u,v,+1)
                minus = shear_row(row,u,v,-1)
                assert tuple(2*x-y for x,y in zip(row,plus)) == minus
                new.extend((plus,minus))
        larger = dict(base)
        for row in new:
            add_basis(larger,row)
        rounds += 1
        if len(larger) == len(base):
            # Stationary dimension under inclusion is exact closure.
            break
        base = larger
        for j in range(n):
            if at[j] is None and any(row[j] != 0 for row in base.values()):
                at[j] = rounds
        assert rounds < n
    return at


def bfs_paths(n, edges, s):
    adjacency = [[] for _ in range(n)]
    for u,v in edges:
        adjacency[u].append(v)
    out = {s:(s,)}
    queue = deque((s,))
    while queue:
        u = queue.popleft()
        for v in adjacency[u]:
            if v not in out:
                out[v] = out[u]+(v,)
                queue.append(v)
    return out


def inverse(word):
    return tuple((u,v,-t) for u,v,t in reversed(word))


def path_commutator(path, amps):
    """Balanced exact physical word; gate sequence is chronological."""
    if len(amps) == 1:
        return ((path[0], path[1], amps[0]),)
    k = len(amps)//2
    uword = path_commutator(path[:k+1],amps[:k])
    vword = path_commutator(path[k:],amps[k:])
    # [V,U] = V U V^-1 U^-1, rightmost applied first.
    return inverse(uword)+inverse(vword)+uword+vword


def apply_word(n,word):
    """Multiply elementary gates on the LEFT of current state transition."""
    a = [list(row) for row in ident(n)]
    for u,v,t in word:
        assert u!=v and t!=0
        a[v] = [x+t*y for x,y in zip(a[v],a[u])]
    return tuple(tuple(row) for row in a)


def path_verify(n,path,amps):
    assert len(set(path)) == len(path)
    u,v = path[0],path[-1]
    a = Q(1)
    for t in amps:
        a *= t
    d = len(amps)
    straight = tuple((x,y,t) for x,y,t in zip(path,path[1:],amps))
    m = apply_word(n,straight)
    assert m[v][u] == a
    w = path_commutator(path,amps)
    m = apply_word(n,w)
    wanted = madd(ident(n),mscale(a,unit(n,v,u)))
    assert m == wanted
    assert apply_word(n,w+inverse(w)) == ident(n)
    assert len(w) <= 2*d*d
    if d & (d-1) == 0:
        assert len(w) == d*d
    # Initial read at v and final read differ by exactly a*x_u.
    assert tuple(x-y for x,y in zip(m[v],ident(n)[v])) == mscale(a,unit(n,v,u))[v]
    return len(w)


def emk_checks():
    i = ident(2)
    j = ((1,0),(0,-1))
    r = ((0,1),(-1,0))
    jr = mm(j,r)
    assert mm(j,j)==i and mm(r,r)==mscale(-1,i)
    assert jr==mscale(-1,mm(r,j))
    group={i}
    frontier=[i]
    while frontier:
        x=frontier.pop()
        for g in (j,r):
            y=mm(g,x)
            if y not in group:
                group.add(y)
                frontier.append(y)
        assert len(group) <= 8
    assert group == {mscale(sign,a) for sign in (-1,1) for a in (i,j,r,jr)}
    assert all(mm(trans(x),x)==i for x in group)
    base={}
    for x in group:
        add_basis(base,tuple(y for row in x for y in row))
    assert len(base)==4
    pplus=mscale(Q(1,2),madd(i,j))
    pminus=mscale(Q(1,2),madd(i,mscale(-1,j)))
    n=mm(mm(pplus,r),pminus)
    assert n==mscale(Q(1,2),madd(r,jr))==unit(2,0,1)
    assert mm(n,n)==mscale(0,i)
    assert madd(mm(j,n),mscale(-1,mm(n,j)))==mscale(2,n)
    # Declared parameter checks, including mandatory inverse and projected link.
    amplitudes=(Q(-3,2),Q(-1),Q(-1,3),Q(1,3),Q(1),Q(3,2),Q(2))
    for t in amplitudes:
        u=madd(i,mscale(t,n))
        assert mm(u,madd(i,mscale(-t,n)))==i
        assert mm(trans(u),u)!=i and u not in group
        assert mm(mm(pplus,u),pminus)==mscale(t,n)
    # The proof of impossibility for nonzero t is the identity
    # [(I+t E12)^T (I+t E12)]_12 = t, not these sampled amplitudes alone.
    return {
        "generated_word_group_order":len(group),
        "generated_associative_rational_algebra_dimension":len(base),
        "nonzero_shear_parameter_checks":len(amplitudes),
        "orthogonality_obstruction":"all J,R words orthogonal; I+t E12 has Gram off-diagonal t"
    }


def run():
    n=4
    allowed=tuple((u,v) for u in range(n) for v in range(n) if u!=v)
    # Check every simple path, cache these exact word witnesses for the graph sweep.
    witnesses={}
    coefficient_checks=0
    grades_checked=0
    for k in range(2,n+1):
        for path in permutations(range(n),k):
            d=k-1
            for amps in ((Q(1),)*d, tuple(Q((-1)**j,j+1) for j in range(d)),
                         tuple(Q(j+2,3) for j in range(d))):
                length=path_verify(n,path,amps)
                coefficient_checks+=1
                witnesses[path]=length
            for colors in product((-1,1),repeat=n):
                parity=1
                for u,v in zip(path,path[1:]):
                    parity *= colors[u]*colors[v]
                assert parity == colors[path[0]]*colors[path[-1]]
                grades_checked+=1

    counts=Counter()
    length_counts=Counter()
    vertex_pairs=0
    for mask in range(1 << len(allowed)):
        edges=tuple(e for j,e in enumerate(allowed) if mask>>j & 1)
        paths=tuple(bfs_paths(n,edges,s) for s in range(n))
        rows=tuple(row_depths(n,edges,r) for r in range(n))
        for s,r in allowed:
            vertex_pairs += 1
            path=paths[s].get(r)
            expected=None if path is None else len(path)-1
            assert rows[r][s]==expected, (mask,s,r,rows[r][s],expected)
            if path is None:
                counts["unreachable"]+=1
            else:
                assert all((a,b) in edges for a,b in zip(path,path[1:]))
                length=witnesses[path]
                assert length <= 2*expected*expected
                counts[str(expected)] += 1
                length_counts[str(length)] += 1

    long_checks={}
    for d in range(1,17):
        path=tuple(range(d+1))
        amps=tuple(Q((-1)**j,j+1) for j in range(d))
        long_checks[str(d)]=path_verify(d+1,path,amps)
    assert vertex_pairs == (1<<len(allowed))*len(allowed)
    return {
        "scope":"exact finite rational linear graph/shear models and declared EMK chart; no physical or learned mechanism",
        "runtime":"Python 3.12 standard library, exact integer/Fraction arithmetic",
        "directed_vertices":n,
        "directed_graphs_checked":1<<len(allowed),
        "ordered_distinct_source_readout_pairs_checked":vertex_pairs,
        "minimum_distinguishing_depth_histogram":dict(sorted(counts.items())),
        "isolating_commutator_primitive_count_histogram_for_reachable_pairs":dict(sorted(length_counts.items())),
        "simple_path_witnesses":len(witnesses),
        "signed_rational_word_coefficient_controls":coefficient_checks,
        "cut_grade_telescope_controls":grades_checked,
        "long_chain_balanced_word_lengths":long_checks,
        "emk_algebra_vs_word":emk_checks(),
        "status":"PASS"
    }


def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--check",action="store_true")
    args=parser.parse_args()
    data=run()
    text=json.dumps(data,indent=2,sort_keys=True)+"\n"
    out=Path(__file__).with_name("graph_result.json")
    if args.write:
        out.write_text(text,encoding="utf-8")
    elif out.read_text(encoding="utf-8") != text:
        raise SystemExit("FAILED: graph_result.json does not equal recomputed controls")
    print(json.dumps(data,sort_keys=True))

if __name__ == "__main__":
    main()
