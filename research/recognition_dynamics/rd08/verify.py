"""RD08 scalar/vector cut synthesis exact controls, Python 3.12 stdlib."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import argparse
import hashlib
import json
import sys

assert sys.version_info[:2] == (3,12)
ROOT=Path(__file__).resolve().parent
I3=((1,0,0),(0,1,0),(0,0,1))
ZERO=(0,0)


def mul(a,b):
    return tuple(tuple(sum(x*y for x,y in zip(r,c)) for c in zip(*b)) for r in a)


def mat(a,b,z):
    return ((1,a,z),(0,1,b),(0,0,1))


def scalar_words():
    totals={}
    for name, amps, depth in (("unit",(-1,1),8),("mixed",(-2,-1,1,2),5)):
        catalog=tuple((k,t) for k,t in product("AB",amps))
        stats={"words":0,"closed":0,"closed_nonzero":0,
               "open_target_pure_nonzero":0,"min_closed_nonzero_depth":None,
               "min_target_pure_nonzero_depth":None,"weighted_checks":0}
        def visit(m,a,b,z,av,bv,n,an,bn):
            assert m==mat(a,b,z)
            stats["words"]+=1
            if a==0:
                assert 2*abs(z)<=av*bv
                if z:
                    stats["open_target_pure_nonzero"]+=1
                    d=stats["min_target_pure_nonzero_depth"]
                    stats["min_target_pure_nonzero_depth"]=n if d is None else min(d,n)
                    assert an>=2 and bn>=1
                if b==0:
                    stats["closed"]+=1
                    assert 4*abs(z)<=av*bv
                    if z:
                        stats["closed_nonzero"]+=1
                        d=stats["min_closed_nonzero_depth"]
                        stats["min_closed_nonzero_depth"]=n if d is None else min(d,n)
                        assert an>=2 and bn>=2
                for p,q in product((1,2,3),repeat=2):
                    e=p*av+q*bv
                    assert e*e>=8*p*q*abs(z)
                    if b==0:
                        assert e*e>=16*p*q*abs(z)
                    stats["weighted_checks"]+=1
            if n==depth:
                return
            for kind,t in catalog:
                if kind=="A":
                    visit(mul(mat(t,0,0),m),a+t,b,z+t*b,av+abs(t),bv,n+1,an+1,bn)
                else:
                    visit(mul(mat(0,t,0),m),a,b+t,z,av,bv+abs(t),n+1,an,bn+1)
        visit(I3,0,0,0,0,0,0,0,0)
        assert stats["min_closed_nonzero_depth"]==4
        assert stats["min_target_pure_nonzero_depth"]==3
        totals[name]=stats
    return totals


def run_word(word):
    m=I3
    for k,t in word:
        m=mul(mat(t,0,0) if k=="A" else mat(0,t,0),m)
    return m


def exact_optima():
    n=0; noise=0
    for p,q,t,sgn in product((F(1,2),F(1),F(3)),(F(1,3),F(2),F(4)),
                           (F(1,5),F(1),F(3,2)),(-1,1)):
        a=q*t; b=sgn*p*t
        w=(("B",b),("A",a),("B",-b),("A",-a))
        z=a*b
        assert run_word(w)==mat(0,0,z)
        E=2*p*abs(a)+2*q*abs(b)
        assert E**2==16*p*q*abs(z)
        b2=2*sgn*p*t
        w2=(("A",a),("B",b2),("A",-a))
        z2=-a*b2
        assert run_word(w2)==mat(0,b2,z2)
        E2=2*p*abs(a)+q*abs(b2)
        assert E2**2==8*p*q*abs(z2)
        n+=2
        for omega in (z,z2):
            for eta in (F(0),F(1,7),F(3,2)):
                # exact lower bound for common observed (0,0)
                xp=(eta,-2*eta/omega); xm=(-eta,2*eta/omega)
                for u,v in (xp,xm):
                    assert abs(u)<=eta and abs(u+omega*v)<=eta
                assert abs(xp[1]-xm[1])==4*eta/abs(omega)
                for u,w0,e0,e1 in product((F(-2),F(1)),(F(-3),F(2)),(-eta,eta),(-eta,eta)):
                    observed=(u+e0,u+omega*w0+e1)
                    est=(observed[1]-observed[0])/omega
                    assert abs(est-w0)<=2*eta/abs(omega)
                    noise+=1
    return {"analytic_optimum_witnesses":n,"sharp_noise_corner_checks":noise}


def vadd(u,v):return tuple(a+b for a,b in zip(u,v))
def vsub(u,v):return tuple(a-b for a,b in zip(u,v))
def neg(u):return tuple(-x for x in u)
def outer(u,v):return tuple(tuple(x*y for y in v) for x in u)
def add2(M,N):return tuple(vadd(r,s) for r,s in zip(M,N))
def neg2(M):return tuple(neg(r) for r in M)
def rank2(M):
    (a,b),(c,d)=M
    return 2 if a*d-b*c else (1 if any(x for r in M for x in r) else 0)
def l1(v):return sum(abs(x) for x in v)


def vector_eval(word):
    a=b=ZERO; Q=((0,0),(0,0)); comp=Q
    au=av=0; nA=nB=0
    for k,t in word:
        assert t!=ZERO
        if k=="A":
            Q=add2(Q,outer(t,b))
            a=vadd(a,t); au+=l1(t); nA+=1
        else:
            comp=add2(comp,outer(a,t))
            b=vadd(b,t); av+=l1(t); nB+=1
    assert add2(Q,comp)==outer(a,b)
    if a==b==ZERO:
        if rank2(Q):
            assert rank2(Q)<=min(nA-1,nB-1)
        assert 4*sum(abs(x) for r in Q for x in r)<=au*av
    return a,b,Q,au,av,nA,nB


def rank_decomp(Q):
    r=rank2(Q)
    if r==0:return []
    if r==2:
        c0,c1=tuple(zip(*Q))
        return [(c0,(1,0)),(c1,(0,1))]
    j=next(j for j in range(2) if Q[0][j] or Q[1][j])
    u=tuple(row[j] for row in Q)
    k=next(k for k in range(2) if u[k])
    v=tuple(F(Q[k][i])/u[k] for i in range(2))
    assert outer(u,v)==Q
    return [(u,v)]


def synth(Q):
    d=rank_decomp(Q)
    if not d:return []
    a=b=ZERO; word=[]
    for u,v in d:
        word += [("B",vsub(v,b)),("A",u)]
        a=vadd(a,u); b=v
    return word+[("B",neg(b)),("A",neg(a))]


def vector_controls():
    counts={"rank_hist":{"0":0,"1":0,"2":0},"tensor_targets":0,
            "closed_unit_vector_words":0,"unit_vector_words":0,
            "nonzero_closed_unit_vector_words":0}
    for a,b,c,d in product((-1,0,1),repeat=4):
        Q=((a,b),(c,d)); r=rank2(Q)
        w=synth(Q)
        aa,bb,out,au,av,na,nb=vector_eval(w)
        assert aa==bb==ZERO and out==Q
        assert len(w)==(2*r+2 if r else 0)
        counts["rank_hist"][str(r)]+=1; counts["tensor_targets"]+=1
    for d in (0,1,2,3,4,5):
        for w in product(tuple(product("AB",((1,0),(-1,0),(0,1),(0,-1)))),repeat=d):
            a,b,Q,au,av,na,nb=vector_eval(w)
            counts["unit_vector_words"]+=1
            if a==b==ZERO:
                counts["closed_unit_vector_words"]+=1
                if rank2(Q):
                    counts["nonzero_closed_unit_vector_words"]+=1
                    assert d>=2*rank2(Q)+2
    trace=((1,0),(0,1))
    w=synth(trace)
    _,_,out,au,av,na,nb=vector_eval(w)
    assert out==trace and len(w)==6 and au==av==4
    counts["trace_witness"]={"minimum_pulses":6,"effort":8,"coarse_bound_squared":32,
                             "actual_effort_squared":64}
    return counts


def calibrated_controls():
    gauge=0; bounds=0; refuse=0
    for g,w,q in product((F(-2),F(1,3),F(3)),(F(-3),F(0),F(2)),(F(-2),F(1,3),F(3))):
        # compare retained readouts at every prefix for entire equivalent pairs
        for word in ((("A",2),("B",-3),("A",-2),("B",3)),
                     (("B",F(1,2)),("A",-1),("B",2),("A",4)),
                     (("B",1),("A",1),("B",-1),("A",-1))):
            u=v=F(1); U=V=F(1)
            for k,t in word:
                if k=="A":u+=t*v; U+=t*V
                else:v+=g*t*w; V+=q*g*t*(w/q)
                assert (u,v)==(U,V)
                gauge+=1
    for g,w,delta,e in product((F(-2),F(-1,4),F(1,4),F(3)),
                                (F(-3),F(0),F(2)),(F(0),F(1,4),F(2)),
                                (F(0),F(1,5),F(1))):
        for de,ze in product((-delta,delta),(-e,e)):
            gh=g+de; z=g*w+ze
            if abs(gh)<=delta:
                refuse+=1
                continue
            what=z/gh
            radius=(e+delta*abs(what))/(abs(gh)-delta)
            assert abs(what-w)<=radius
            bounds+=1
    return {"same_transcript_prefix_checks":gauge,
            "calibrated_ratio_bound_checks":bounds,
            "zero_lower_gain_refusals":refuse}


def run():
    return {"status":"PASS","runtime":"Python 3.12 standard library integer/Fraction",
            "scope":"Exact declared finite-word controls; analytic proofs in THEOREM.md",
            "scalar_word_sweeps":scalar_words(),"scalar_optima_and_noise":exact_optima(),
            "vector":vector_controls(),"calibration":calibrated_controls(),
            "source_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                             for p in ("THEOREM.md","verify.py")}}

if __name__=="__main__":
    p=argparse.ArgumentParser(); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    args=p.parse_args()
    s=json.dumps(run(),sort_keys=True,indent=2)+"\n"
    out=ROOT/"result.json"
    if args.write:out.write_text(s)
    else:assert out.read_text()==s,"replay mismatch"
    print(s,end="")
