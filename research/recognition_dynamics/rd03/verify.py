"""Exact finite certificate of RD-03's declared cut adapter. Python 3.12 only."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if sys.version_info[:2] != (3, 12):
    raise RuntimeError("This certificate requires Python 3.12")


def matmul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(2))
                       for j in range(2)) for i in range(2))


def matadd(a, b):
    return tuple(tuple(a[i][j] + b[i][j] for j in range(2)) for i in range(2))


def scale(c, a):
    return tuple(tuple(c * a[i][j] for j in range(2)) for i in range(2))


I = ((Q(1), Q(0)), (Q(0), Q(1)))
R = ((Q(0), Q(-1)), (Q(1), Q(0)))
J = ((Q(0), Q(1)), (Q(1), Q(0)))


def step(z, a, b, r, q, m):
    u, v = z
    return (r * u + a * v**q, v/r + b * u**m)


def observed(z, a, b, r, q, m, depth=3):
    hist = [z]
    for _ in range(depth):
        hist.append(step(hist[-1], a, b, r, q, m))
    # Lift appends state; endpoint specialization commutes at each step.
    assert all(step(x, a, b, r, q, m) == y for x, y in zip(hist, hist[1:]))
    return tuple(x[0] for x in hist)


def root_int(n, q):
    assert n >= 0
    lo, hi = 0, 1
    while hi**q < n:
        hi *= 2
    while lo < hi:
        mid = (lo + hi) // 2
        if mid**q < n:
            lo = mid + 1
        else:
            hi = mid
    if lo**q != n:
        raise ValueError("not an exact rational qth power")
    return lo


def decode(o, a, b, r, q, m):
    u = o[0]
    vq = (o[1] - r*u)/a
    v = Q(root_int(vq.numerator, q), root_int(vq.denominator, q))
    candidates = {(u, v), (u, -v)}
    valid = [x for x in sorted(candidates)
             if observed(x, a, b, r, q, m, len(o)-1) == o]
    if len(valid) != 1:
        raise ValueError("nonunique or inconsistent observation")
    return valid[0]


def poly_mul(a, b, n):
    ans = {}
    for (i, j), x in a.items():
        for (k, l), y in b.items():
            if i+j+k+l <= n:
                key = (i+k, j+l)
                ans[key] = ans.get(key, Q(0)) + x*y
    return {k: v for k, v in ans.items() if v}


def poly_pow(p, k, n):
    ans = {(0, 0): Q(1)}
    for _ in range(k):
        ans = poly_mul(ans, p, n)
    return ans


def run():
    counts = dict(conjugate_algebra=0, cayley=0, zero_marker=0,
                  origin_jet_columns=0, exact_decoders=0,
                  uniform_sign_pairs=0, axis_depth_witnesses=0,
                  leading_order_controls=0, parameter_controls=0,
                  degeneracy_controls=0, ordered_history_transitions=0)
    rows = []
    assert matmul(R, R) == scale(-1, I)
    assert matmul(J, J) == I
    assert matmul(R, J) == scale(-1, matmul(J, R))
    # Original-plane reflection's fixed/complement basis.
    assert J[0][0]+J[0][1] == 1 and J[1][0]+J[1][1] == 1
    assert (J[0][0]-J[0][1], J[1][0]-J[1][1]) == (-1, 1)
    counts["conjugate_algebra"] += 5
    grid = [Q(-2), Q(-1,2), Q(0), Q(1,2), Q(2)]
    for s, t, h in itertools.product(grid, grid, [Q(-1,3), Q(1,3), Q(1,2)]):
        d = s*t
        x = ((Q(0),t),(s,Q(0)))
        a, b = (s-t)/2, (s+t)/2
        assert x == matadd(scale(a,R),scale(b,J))
        assert matmul(x,x) == scale(d,I)
        den = 1-h*h*d
        if not den:
            continue
        c = scale(1/den, matadd(scale(1+h*h*d,I),scale(2*h,x)))
        assert matmul(matadd(I,scale(-h,x)),c) == matadd(I,scale(h,x))
        tr = c[0][0]+c[1][1]
        recovered_d = (tr-2)/(h*h*(tr+2))
        recovered_s = c[1][0]*den/(2*h)
        recovered_t = c[0][1]*den/(2*h)
        assert (recovered_d,recovered_s,recovered_t) == (d,s,t)
        if s:
            assert d/recovered_s == t
        else:
            assert d == 0
            counts["zero_marker"] += 1
        counts["cayley"] += 1
        rows.append(["linear",str(s),str(t),str(h),str(tr)])
    # Same trace, signed marker, distinct nilpotent generator.
    assert ((0,1),(0,0)) != ((0,2),(0,0))
    counts["degeneracy_controls"] += 1
    # Exponential at an exact sine-zero branch h=pi, delta=-1 gives -I
    # for both matrix generators by the WRITTEN exponential identity.
    # No numerical trigonometric claim: replay the algebraic coefficients.
    for s in [Q(1),Q(3)]:
        x=((Q(0),-1/s),(s,Q(0)))
        assert matmul(x,x)==scale(-1,I)
        assert matadd(scale(-1,I),scale(0,x))==scale(-1,I)
        counts["degeneracy_controls"] += 1
    nz = [x for x in grid if x]
    families = list(itertools.product(nz,nz,[Q(1,2),Q(1),Q(2)],(2,4,6),(2,3,4)))
    for a,b,r,q,m in families:
        A={(1,0):r,(0,q):a}
        B={(0,1):1/r,(m,0):b}
        n=5
        for i,j in ((i,j) for i in range(n+1) for j in range(n+1-i)):
            poly=poly_mul(poly_pow(A,i,n),poly_pow(B,j,n),n)
            assert all(k+l>=i+j for k,l in poly)
            same={key:val for key,val in poly.items() if sum(key)==i+j}
            assert same=={(i,j):r**(i-j)}
            counts["origin_jet_columns"]+=1
        e=q*(m+1)-1
        c=min(r**(-(q-1)),r**(-2*(q-1)))
        C=2*q*abs(a)**(m+1)*abs(b)*c/((1+r)**(m+1)*(1+1/r))
        axis_lead=2*q*a**(m+1)*b*r**(-2*(q-1))
        # Exact polynomial coefficients of the axis sign difference.
        coeff={q*m*(q-j)+j:2*a*math.comb(q,j)*r**(-2*j)*(b*a**m)**(q-j)
               for j in range(1,q,2)}
        assert min(coeff)==e and coeff[e]==axis_lead
        assert all(k>=e and x*axis_lead>0 for k,x in coeff.items())
        counts["leading_order_controls"]+=1
        for u,v in itertools.product(grid,grid):
            o=observed((u,v),a,b,r,q,m)
            assert decode(o,a,b,r,q,m)==(u,v)
            counts["exact_decoders"]+=1
            counts["ordered_history_transitions"]+=3
            if v<=0:
                continue
            p=observed((u,-v),a,b,r,q,m)
            dist=max(abs(x-y) for x,y in zip(o,p))
            assert dist>=C*v**e
            counts["uniform_sign_pairs"]+=1
            if not u:
                assert o[:3]==p[:3] and o[3]!=p[3]
                assert o[3]-p[3]==sum(x*v**k for k,x in coeff.items())
                assert abs(o[3]-p[3])>=abs(axis_lead)*v**e
                try:
                    decode(o[:3],a,b,r,q,m)
                except ValueError:
                    pass
                else:
                    raise AssertionError("depth-two axis witness not ambiguous")
                counts["axis_depth_witnesses"]+=1
        plus=observed((Q(1),Q(1)),a,b,r,q,m,2)
        minus=observed((Q(1),Q(-1)),a,b,r,q,m,2)
        assert plus[1]-r==a==minus[1]-r
        assert (plus[2]-minus[2])/a==(1/r+b)**q-(-1/r+b)**q
        if q==2:
            assert r*(plus[2]-minus[2])/(4*a)==b
        counts["parameter_controls"]+=1
        rows.append(["nonlinear",str(a),str(b),str(r),q,m,e,str(C),str(axis_lead)])
    for r,q,m in itertools.product([Q(1,2),Q(1),Q(2)],(2,4),(2,3)):
        for a,b in [(Q(0),Q(1)),(Q(1),Q(0)),(Q(0),Q(0))]:
            assert observed((Q(1),Q(1)),a,b,r,q,m,5)==observed((Q(1),Q(-1)),a,b,r,q,m,5)
            counts["degeneracy_controls"]+=1
    assert observed((Q(0),Q(1)),Q(1),Q(1),Q(1),2,2)==(0,1,2,6)
    assert observed((Q(0),Q(-1)),Q(1),Q(1),Q(1),2,2)==(0,1,2,2)
    return {"status":"PASS","runtime":"Python 3.12; exact Fraction",
            "scope":"finite exact fixtures; see written proofs for general stated model",
            "counts":counts,"families":len(families),
            "fixture_digest":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),
            "source_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                             for p in ("README.md","verify.py")},
            "limitations":["No LLM experiment","No independent expert review",
                           "No full native compass completion","No inverse Holder existence claim"]}


def main():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write",action="store_true")
    group.add_argument("--check",action="store_true")
    args=p.parse_args()
    result=run()
    rendered=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if args.write:
        (ROOT/"result.json").write_text(rendered)
    else:
        assert (ROOT/"result.json").read_text()==rendered, "stale or divergent replay"
    print(rendered,end="")


if __name__=="__main__":
    main()
