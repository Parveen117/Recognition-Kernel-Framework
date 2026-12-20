"""Exact finite controls for RB2/RB3 and the EMK cut-birth adapter.
Python 3.12, stdlib only; general proofs are in THEOREM.md.
"""
from fractions import Fraction as F
from itertools import product
from math import factorial
from pathlib import Path
import argparse
import hashlib
import json
import sys

assert sys.version_info[:2] == (3, 12)
ROOT = Path(__file__).resolve().parent
I2 = ((1, 0), (0, 1))


def eye(n):
    return tuple(tuple(int(i == j) for j in range(n)) for i in range(n))


def mul(a, b):
    return tuple(tuple(sum(x*y for x, y in zip(row, col))
                       for col in zip(*b)) for row in a)


def add(a, b):
    return tuple(tuple(x+y for x, y in zip(r, s)) for r, s in zip(a, b))


def scale(a, c):
    return tuple(tuple(c*x for x in r) for r in a)


def rref(rows, n):
    m = [list(map(F, r)) for r in rows]
    i = 0
    pivots = []
    for j in range(n):
        k = next((k for k in range(i, len(m)) if m[k][j]), None)
        if k is None:
            continue
        m[i], m[k] = m[k], m[i]
        a = m[i][j]
        m[i] = [x/a for x in m[i]]
        for k in range(len(m)):
            if k != i:
                b = m[k][j]
                m[k] = [x-b*y for x, y in zip(m[k], m[i])]
        pivots.append(j)
        i += 1
    return tuple(tuple(r) for r in m[:i]), tuple(pivots)


def basis(rows, n):
    return rref(rows, n)[0]


def rank(rows, n):
    return len(basis(rows, n))


def null(rows, n):
    rr, p = rref(rows, n)
    # Column-basis matrix for the nullspace; rows may be empty.
    vecs = []
    for j in range(n):
        if j in p:
            continue
        v = [F(0)]*n
        v[j] = F(1)
        for r, k in zip(rr, p):
            v[k] = -r[j]
        vecs.append(v)
    return tuple(tuple(v[i] for v in vecs) for i in range(n))


def restriction(rows, sub):
    return mul(rows, sub)


def bin_mats(n):
    return [tuple(tuple(v[i*n:(i+1)*n]) for i in range(n))
            for v in product((0, 1), repeat=n*n)]


def linear_gain():
    # Old C sees coordinate 0; old identity actions; K=span(e1,e2).
    # Independent rank of the actual stacked readouts and nullspace.
    old = ((1, 0, 0),)
    k = null(old, 3)
    counts = dict(single=0, positive_total_zero_target=0, complete=0,
                  pair_bank=0, synergistic=0, basis_invariance=0)
    for t in bin_mats(3):
        rt = mul(old, t)
        g = restriction(rt, k)
        nr = null(old + rt, 3)
        dim_drop = len(k[0])-len(nr[0])
        assert dim_drop == rank(g, 2)
        for l in product((0, 1), repeat=3):
            d = restriction((l,), k)
            d0 = rank(d, 2)
            d1 = rank(restriction((l,), nr), len(nr[0]))
            gain = d0 + rank(g, 2)-rank(g+d, 2)
            assert gain == d0-d1
            assert (d1 == 0) == (rank(old+rt+(l,), 3) == rank(old+rt, 3))
            counts["single"] += 1
            counts["positive_total_zero_target"] += bool(dim_drop and not gain and d0)
            counts["complete"] += (d1 == 0)
    # All two-cut restricted binary row banks, linear binary targets;
    # repeat using nontrivial rational coordinate changes in K.
    rows = list(product((0, 1), repeat=2))
    for a, b, d in product(rows, repeat=3):
        g1, g2, D = (a,), (b,), (d,)
        def gain(g, D):
            return rank(g, 2)+rank(D, 2)-rank(g+D, 2)
        g = g1+g2
        expected = rank(D, 2)-rank(restriction(D, null(g, 2)), 2-rank(g, 2))
        assert gain(g, D) == expected
        counts["pair_bank"] += 1
        counts["synergistic"] += (not gain(g1, D) and not gain(g2, D) and expected > 0)
        for change in (((1, 1), (0, 1)), ((0, 1), (-1, 0)), ((F(2), 0), (0, F(1, 3)))):
            assert gain(mul(g, change), mul(D, change)) == expected
            counts["basis_invariance"] += 1
    assert counts["synergistic"] > 0
    return counts


def word_filtration():
    # 2x2 total matrices, one old action A and one newly admitted T.
    # Cayley-Hamilton ensures powers of A lie in span {I,A}.
    counts = {"models": 0, "bank_comparisons": 0, "target_checks": 0,
              "strict_round_histogram": {}}
    for A, T, c in product(bin_mats(2), bin_mats(2), product((0, 1), repeat=2)):
        old = (c,)
        bank = basis(old+mul(old, A), 2)
        assert basis(bank+mul(bank, A), 2) == bank
        start = len(bank)
        strict = 0
        # row-space dual of (3); compare to brute-force packets
        # with old-word blocks in {I,A}, at most j T actions.
        for j in range(3):
            full = []
            for k in range(j+1):
                for blocks in product((I2, A), repeat=k+1):
                    row = mul(old, blocks[-1])
                    for B in reversed(blocks[:-1]):
                        row = mul(mul(row, T), B)
                    full.extend(row)
            assert basis(full, 2) == bank
            K = null(full, 2)
            for l in product((0, 1), repeat=2):
                ambig = rank(restriction((l,), K), len(K[0]))
                assert (not ambig) == (basis(bank+(l,), 2) == bank)
                counts["target_checks"] += 1
            counts["bank_comparisons"] += 1
            new = basis(bank + mul(bank, T) + mul(mul(bank, T), A), 2)
            if new != bank:
                strict += 1
            bank = new
        assert strict <= 2-start
        assert basis(bank+mul(bank, A)+mul(bank, T), 2) == bank
        counts["models"] += 1
        key = str(strict)
        counts["strict_round_histogram"][key] = counts["strict_round_histogram"].get(key, 0)+1
    sharp = []
    for k in range(1, 9):
        n = k+1
        c = (eye(n)[0],)
        t = tuple(tuple(int(j == i+1) for j in range(n)) for i in range(n))
        rows = c
        term = c
        for j in range(k+1):
            assert rank(rows, n) == j+1
            assert bool(term[0][-1]) == (j == k)
            term = mul(term, t)
            rows += term
        assert not any(term[0])
        for h in (F(-2), F(-1, 3), F(1, 5), F(3)):
            term = c
            exp_row = scale(c, 0)
            for j in range(n):
                exp_row = add(exp_row, scale(term, h**j/factorial(j)))
                term = mul(term, t)
            assert exp_row[0][-1] == h**k/factorial(k)
        sharp.append({"dimension": n, "necessary_T_count": k})
    counts["sharp_filtration_witnesses"] = sharp
    return counts


def cayley():
    R = ((0, 1), (-1, 0))
    J = ((1, 0), (0, -1))
    assert mul(R, R) == scale(I2, -1)
    assert mul(J, J) == I2
    assert mul(R, J) == scale(mul(J, R), -1)
    counts = {"hyperbolic": 0, "circular": 0, "nilpotent": 0,
              "singular_excluded": 0, "closed_interval_checks": 0}
    for a, b, t in product(range(-3,4), range(-3,4), (F(-2),F(-1,2),F(0),F(1,3),F(1),F(2))):
        x = add(scale(R,a),scale(J,b))
        delta = b*b-a*a
        assert mul(x,x) == scale(I2,delta)
        den = 1-t*t*delta
        if den == 0:
            counts["singular_excluded"] += 1
            continue
        u = scale(add(scale(I2,1+t*t*delta),scale(x,2*t)),1/den)
        assert mul(add(I2,scale(x,-t)),u) == add(I2,scale(x,t))
        key = "hyperbolic" if delta>0 else "circular" if delta<0 else "nilpotent"
        counts[key] += 1
        for v in (F(1,3),F(-1),F(2)):
            y = u[0][1]*v
            halfgap = abs(F(2)*t*v*a/den)
            assert abs(y) == halfgap
            for eta in (F(0), halfgap/2, halfgap, halfgap+1):
                disjoint = max(y-eta,-y-eta)>min(y+eta,-y+eta)
                assert disjoint == (halfgap>eta)
                counts["closed_interval_checks"] += 1
    # Exact circular alias versus quarter-turn: never approximate pi.
    for m in (I2, scale(I2,-1)):
        assert m[0][1] == 0 and mul(m,m)==I2
    assert R[0][1] == 1 and mul(R,R)==scale(I2,-1)
    return counts


def run():
    return {"status": "PASS", "runtime": "Python 3.12 integer/Fraction",
            "scope": "Exact finite controls; proofs under declared access/target assumptions in THEOREM.md",
            "RB2": linear_gain(), "RB3": word_filtration(), "EMK": cayley(),
            "source_sha256": {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                              for p in ("THEOREM.md","verify.py")}}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument("--write",action="store_true")
    a.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=json.dumps(run(),indent=2,sort_keys=True)+"\n"
    result=ROOT/"result.json"
    if args.write:
        result.write_text(data)
    else:
        assert data==result.read_text(),"replay mismatch"
    print(data,end="")
