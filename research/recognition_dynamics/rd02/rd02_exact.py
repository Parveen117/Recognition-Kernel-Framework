"""Exact finite controls for RD-02 group-average closure and anchored margin.

Python 3.12, standard library. No numerical FFT or trigonometric approximations.
The written theorem establishes the general identities; this program replays
rational finite witnesses and exact cyclotomic character-sum controls.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

ZERO, ONE = F(0), F(1)
SCHEMA = "rd02-group-closure-v1"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tensor_digest(x):
    return digest([[str(c) for c in row] for row in x])


def grid(p):
    return product(range(p), repeat=2)


def derotate(x, p):
    return tuple(tuple(x[a*p+b][(a+b+k)%p] for k in range(p))
                 for a,b in grid(p))


def restore(q, p):
    return tuple(tuple(q[a*p+b][(c-a-b)%p] for c in range(p))
                 for a,b in grid(p))


def translate(x, p, r, s):
    return tuple(tuple(x[((a+r)%p)*p+(b+s)%p][(c+r+s)%p] for c in range(p))
                 for a,b in grid(p))


def avg_row(q, p):
    return tuple(sum((row[k] for row in q), ZERO)/p**2 for k in range(p))


def projection(x, p):
    qbar = avg_row(derotate(x,p),p)
    return restore((qbar,)*p**2,p),qbar


def direct_group_projection(x, p):
    return tuple(tuple(
        sum((x[((a+r)%p)*p+(b+s)%p][(c+r+s)%p]
             for r,s in grid(p)), ZERO)/p**2 for c in range(p))
        for a,b in grid(p))


def minus(x, y):
    return tuple(tuple(a-b for a,b in zip(u,v)) for u,v in zip(x,y))


def norm2(x, p):
    # The row norm averages over input pairs and SUMS over output coordinates.
    return sum((c*c for row in x for c in row), ZERO)/p**2


def dot(x, y, p):
    return sum((a*b for u,v in zip(x,y) for a,b in zip(u,v)), ZERO)/p**2


def group_defect(x, p):
    return sum((norm2(minus(translate(x,p,r,s),x),p)
                for r,s in grid(p)), ZERO)/p**2


def generator_defect(x, p):
    return sum((norm2(minus(translate(x,p,r,s),x),p)
                for r,s in ((1,0),(0,1))), ZERO)


def diag_error_count(x, p):
    q = derotate(x,p)
    # Ties are failures of unique recognition, irrespective of an argmax rule.
    return sum(row[0] <= max(row[1:]) for row in q)


def polynomial_trim(a):
    a = list(a)
    while len(a)>1 and a[-1]==0:
        a.pop()
    return a


def polynomial_divmod(a, b):
    """Integer division by a monic polynomial; coefficient order ascending."""
    a,b = polynomial_trim(a),polynomial_trim(b)
    require(b[-1]==1,"divisor not monic")
    q = [0]*max(1,len(a)-len(b)+1)
    while len(a)>=len(b) and a!=[0]:
        k = len(a)-len(b)
        c = a[-1]
        q[k] = c
        for j,d in enumerate(b):
            a[k+j]-=c*d
        a=polynomial_trim(a)
    return polynomial_trim(q),a


def cyclotomic(p):
    """Build Φ_p exactly from z^p-1 = product over divisors Φ_d."""
    phis={}
    for n in range(1,p+1):
        f=[-1]+[0]*(n-1)+[1]
        for d in range(1,n):
            if n%d==0:
                f,rem=polynomial_divmod(f,phis[d])
                require(rem==[0],"nonexact cyclotomic division")
        phis[n]=f
    return phis[p]


def character_controls(p):
    """Group sum of character multipliers in Q[z]/(Φ_p); no complex floats."""
    phi=cyclotomic(p)
    resonant=0
    for u,v,w in product(range(p),repeat=3):
        poly=[0]*p
        for r,s in grid(p):
            poly[((u+w)*r+(v+w)*s)%p]+=1
        _,rem=polynomial_divmod(poly,phi)
        on_line=(u+w)%p==0 and (v+w)%p==0
        require(rem==([p**2] if on_line else [0]),"character resonance mismatch")
        resonant+=on_line
    require(resonant==p,"wrong resonance line cardinality")
    return {"p":p,"phi_coefficients_ascending":phi,
            "characters":p**3,"resonant":resonant}


# Exact lower gap at these p; other p use the weaker rational consequence
# sin(π/p)>=2/p. The general trigonometric formula is proved in the document.
EXACT_GAP={2:F(4),3:F(3),4:F(2),6:F(1)}


def certify(name,x,p,expected=None):
    require(p>=2 and len(x)==p**2 and all(len(row)==p for row in x),"bad shape")
    proj,qbar=projection(x,p)
    require(proj==direct_group_projection(x,p),"projection implementations disagree")
    res=minus(x,proj)
    r2=norm2(res,p)
    require(projection(proj,p)[0]==proj,"not idempotent")
    require(dot(res,proj,p)==0,"orthogonality failed")
    require(norm2(x,p)==norm2(proj,p)+r2,"Pythagorean identity failed")
    for r,s in grid(p):
        require(translate(proj,p,r,s)==proj,"projection not invariant")
        require(translate(translate(x,p,1,1),p,r,s)==translate(x,p,r+1,s+1),
                "translation composition failed")
    mean_defect=group_defect(x,p)
    require(mean_defect==2*r2,"group-average closure identity failed")
    gen=generator_defect(x,p)
    rational_gap=EXACT_GAP.get(p,F(16,p*p))
    require(rational_gap*r2<=gen<=8*r2,"generator bound failed")
    gamma=qbar[0]-max(qbar[1:])
    failures=diag_error_count(x,p)
    bound=None
    tied_rows=0
    row_errors=derotate(x,p)
    if gamma>0:
        bound=min(ONE,2*r2/(gamma*gamma))
        require(F(failures,p**2)<=bound,"margin population bound failed")
        for row in row_errors:
            if row[0]<=max(row[1:]):
                row_r2=sum(((a-b)**2 for a,b in zip(row,qbar)),ZERO)
                require(2*row_r2>=gamma*gamma,"margin row inequality failed")
                if 2*row_r2==gamma*gamma:
                    tied_rows+=1
    if expected:
        require(failures==expected["failures"],"counterexample failure count differs")
        require(r2==expected["r2"],"counterexample residual differs")
        require(gamma==expected["margin"],"counterexample margin differs")
        if "sharp_rows" in expected:
            require(tied_rows==expected["sharp_rows"],"row-sharp witness differs")
        if "generator_ratio" in expected:
            require(r2>0 and gen==expected["generator_ratio"]*r2,
                    "sharp spectral bound witness differs")
    return {"case":name,"p":p,"tensor_sha256":tensor_digest(x),
            "projection_sha256":tensor_digest(proj),"residual2":str(r2),
            "mean_group_defect2":str(mean_defect),"generator_defect2":str(gen),
            "rational_gap_checked":str(rational_gap),"margin":str(gamma),
            "unique_recognition_failures":failures,
            "population_bound":None if bound is None else str(bound),
            "row_sharp_failure_witnesses":tied_rows}


def delta(p,k):
    return tuple(ONE if j==k else ZERO for j in range(p))


def fixtures():
    rng=random.Random(20261220)
    for p in (2,3,4,5,6,7):
        n=p**2
        yield "correct_oracle",p,restore((delta(p,0),)*n,p),{"failures":0,"r2":ZERO,"margin":ONE}
        yield "unanchored_wrong_offset",p,restore((delta(p,1),)*n,p),{"failures":n,"r2":ZERO,"margin":-ONE}
        yield "collapsed_uniform",p,((F(1,p),)*p,)*n,{"failures":n,"r2":ZERO,"margin":ZERO}
        # The projected margin is positive; one wrong/tied row is compensated
        # equally by the others so the exact average remains the announced qbar.
        q=(F(3,4),F(1,4))+(ZERO,)*(p-2)
        for name,amount,sharp in (("margin_tie",F(1,4),1),
                                  ("strictly_wrong_row",F(3,8),0)):
            first=(q[0]-amount,q[1]+amount)+q[2:]
            other=(q[0]+amount/(n-1),q[1]-amount/(n-1))+q[2:]
            rows=(first,)+(other,)*(n-1)
            require(all(sum(row)==ONE and all(c>=0 for c in row) for row in rows),
                    "invalid probability witness")
            expected_r2=F(2)*amount**2/(n-1)
            yield name,p,restore(rows,p),{"failures":1,"r2":expected_r2,
                "margin":F(1,2),"sharp_rows":sharp}
        # Random tensors include valid rational probability vectors and signed,
        # row-centered scores. The probability rows have rational denominators.
        for i in range(5):
            rows=[]
            for _ in range(n):
                w=[rng.randint(1,9) for _ in range(p)]
                rows.append(tuple(F(a,sum(w)) for a in w))
            yield f"seeded_probability_{i}",p,tuple(rows),None
            score=[]
            for _ in range(n):
                w=[F(rng.randint(-9,9),5) for _ in range(p)]
                m=sum(w)/p
                score.append(tuple(a-m for a in w))
            yield f"seeded_centered_logit_{i}",p,tuple(score),None
        if p in EXACT_GAP:
            # Exact rational eigenfunctions of the cycle at frequency one.
            sequence={2:[1,-1],3:[2,-1,-1],4:[1,0,-1,0],
                      6:[2,1,-1,-2,-1,1]}[p]
            v=tuple((F(sequence[a]),F(-sequence[a]))+(ZERO,)*(p-2)
                    for a,b in grid(p))
            yield "sharp_generator_lower",p,restore(v,p),{
                "r2":norm2(v,p),"failures":sum(row[0]<=max(row[1:]) for row in v),
                "margin":ZERO,"generator_ratio":EXACT_GAP[p]}
        if p%2==0:
            v=tuple((F((-1)**(a+b)),F(-(-1)**(a+b)))+(ZERO,)*(p-2)
                    for a,b in grid(p))
            yield "sharp_generator_upper",p,restore(v,p),{
                "r2":norm2(v,p),"failures":sum(row[0]<=max(row[1:]) for row in v),
                "margin":ZERO,"generator_ratio":F(8)}


def run():
    rows=[certify(name,x,p,expected) for name,p,x,expected in fixtures()]
    chars=[character_controls(p) for p in (2,3,4,5,6,7,8,9)]
    source=Path(__file__)
    payload={"schema":SCHEMA,"source_sha256":file_digest(source),
             "derivation_sha256":file_digest(source.with_suffix(".md")),
             "rational_tensor_cases":len(rows),
             "character_controls":sum(r["characters"] for r in chars),
             "positive_margin_cases":sum(r["population_bound"] is not None for r in rows),
             "character_tables":chars,"cases":rows,
             "negative_controls":["unanchored_wrong_offset","collapsed_uniform",
                                  "margin_tie","strictly_wrong_row"],
             "scope":"finite rational controls, not a causal neural or full native carrier result"}
    return {"payload":payload,"sha256":digest(payload)}


def main():
    if sys.version_info[:2]!=(3,12):
        raise SystemExit("Python 3.12 required")
    parser=argparse.ArgumentParser()
    target=parser.add_mutually_exclusive_group()
    target.add_argument("--output",type=Path)
    target.add_argument("--verify",type=Path)
    args=parser.parse_args()
    result=run()
    if args.verify and json.loads(args.verify.read_text())!=result:
        raise SystemExit("FAIL: exact group-closure replay differs")
    if args.output:
        with args.output.open("x") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
    p=result["payload"]
    print("PASS:",p["rational_tensor_cases"],"exact rational tensors;",
          p["character_controls"],"exact cyclotomic character controls;",
          p["positive_margin_cases"],"positive-margin cases;",result["sha256"])


if __name__=="__main__":
    main()
