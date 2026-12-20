"""Exact Fraction fixtures for RD-05. Python 3.12 only."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path

if sys.version_info[:2] != (3, 12):
    raise RuntimeError("Python 3.12 only")
ROOT = Path(__file__).resolve().parent


def dot(u, v):
    return sum((x*y for x,y in zip(u,v)), Q(0))


def add(u,v):
    return tuple(x+y for x,y in zip(u,v))


def scale(c,u):
    return tuple(c*x for x in u)


def matvec(A,x):
    return tuple(dot(row,x) for row in A)


def max0(x):
    return max(Q(0),x)


def cancel_scalar(value, r1, r2):
    """Choose channel outputs in permitted scalar balls."""
    s = Q(1) if value >= 0 else Q(-1)
    a = -s*min(abs(value),r1)
    b = -s*min(abs(value+a),r2)
    assert abs(a)<=r1 and abs(b)<=r2
    assert abs(value+a+b)==max0(abs(value)-r1-r2)
    return a,b


def sets_after(S, readings, eta):
    bounds=sorted(set(readings[i]-eta for i in S) | set(readings[i]+eta for i in S))
    replies=bounds+[(a+b)/2 for a,b in zip(bounds,bounds[1:])]
    out=set()
    for y in replies:
        subset=tuple(i for i in S if abs(y-readings[i])<=eta)
        if subset:out.add(subset)
    return tuple(sorted(out))


def adaptive(table, targets, eta, max_depth=3):
    @lru_cache(None)
    def R(S,k):
        if len({targets[i] for i in S})<=1:return True
        if not k:return False
        return any(all(R(nextS,k-1) for nextS in sets_after(S,a,eta)) for a in table)
    full=tuple(range(len(targets)))
    return next((k for k in range(max_depth+1) if R(full,k)),None)


def fixed(table,targets,eta):
    for k in range(len(table)+1):
        for subset in itertools.combinations(table,k):
            if all(targets[i]==targets[j] or any(abs(a[i]-a[j])>2*eta for a in subset)
                   for i,j in itertools.combinations(range(len(targets)),2)):
                return k
    return None


def run():
    counts=dict(linear_quotient=0,compatible_radius=0,unrestricted_zero_radius=0,
                isospectral_words=0,isospectral_source_families=0,
                two_read_minimax_controls=0,sector_pointwise_controls=0,
                sector_margin_controls=0,uncalibrated_collision_controls=0,
                metric_extension_controls=0,calibration_scale_controls=0,
                adaptive_binary_tables=0,adaptive_noise_failures=0,
                adaptive_persistence_controls=0)
    records=[]
    # Orthogonal target/nuisance image frame, rational Euclidean coordinates.
    p=(Q(3,5),Q(4,5));q=(Q(-4,5),Q(3,5))
    assert dot(p,q)==0 and dot(p,p)==dot(q,q)==1
    for gamma,b,c in itertools.product((Q(1,5),Q(1),Q(3)),(-2,0,3),(Q(1,2),Q(2))):
        B=add(scale(b,p),scale(gamma,q));C=scale(c,p)
        H=tuple((x,y,Q(0)) for x,y in zip(B,C))
        # Nuisance cancels precisely the p-component of target image.
        z=(Q(1),-Q(b)/c,Q(0)); assert matvec(H,z)==scale(gamma,q)
        D=scale(1/gamma,q)
        assert tuple(dot(D,col) for col in zip(*H))==(1,0,0)
        assert dot(D,D)==1/gamma**2
        for eta in (Q(0),Q(1,32),Q(2)):
            xp=scale(eta/gamma,z); xm=scale(-eta/gamma,z)
            yp=add(matvec(H,xp),scale(-eta,q))
            ym=add(matvec(H,xm),scale(eta,q))
            assert yp==ym==(0,0)
            assert xp[0]-xm[0]==2*eta/gamma
            counts["linear_quotient"]+=1
        for frac in (0,Q(1,4),Q(1,2),1):
            d=gamma*frac
            E=tuple((-d*qi,Q(0),Q(0)) for qi in q)
            HD=tuple(add(h,e) for h,e in zip(H,E))
            assert matvec(HD,z)==scale(gamma-d,q)
            assert sum(e[0]**2 for e in E)==d*d
            counts["compatible_radius"]+=1
        for d in (Q(1,1000),Q(-1,1000000)):
            leak=tuple((Q(0),Q(0),d*qi) for qi in q)
            HD=tuple(add(h,e) for h,e in zip(H,leak))
            blind=(1,-Q(b)/c,-gamma/d)
            assert matvec(HD,blind)==(0,0) and blind[0]==1
            counts["unrestricted_zero_radius"]+=1
        records.append(["quotient",str(gamma),b,str(c)])
    # Isospectral all-depth loss: triangles have diagonal-driven char polynomial.
    for rho,rnorm,mu,a,d in (
        (rho,rnorm,mu,a,d)
        for rho,rnorm in ((Q(3,4),Q(5,4)),(Q(4,3),Q(5,3)),(Q(5,12),Q(13,12)))
        for mu,a,d in itertools.product((1/rho,rho),(Q(-2),Q(3,2)),(Q(1,1000),Q(-2,7)))
    ):
        assert 1+rho*rho==rnorm*rnorm
        H=((rho,a,d),(Q(0),mu,Q(0)),(Q(0),Q(0),mu))
        assert tuple(H[i][i] for i in range(3))==(rho,mu,mu)
        x=(Q(0),-d/a,Q(1))
        assert x[1]!=0
        for k in range(25):
            assert x[0]==0
            x=matvec(H,x)
            assert x[1]==-d/a*mu**(k+1) and x[2]==mu**(k+1)
            counts["isospectral_words"]+=1
        # Verify generic recurrence separately, including repeated rates.
        initial=(Q(2,3),Q(-1,4),Q(5,7)); y=initial
        for k in range(8):
            exact=rho**k*initial[0]+(a*initial[1]+d*initial[2])*sum(
                (rho**(k-1-j)*mu**j for j in range(k)),Q(0))
            assert y[0]==exact
            y=matvec(H,y)
        counts["isospectral_source_families"]+=1
        for W,eta in itertools.product((Q(0),Q(3)),(Q(0),Q(1,20),Q(2,3))):
            # Choose opposite feasible noise/w signs so target extrema are opposite.
            sign_d=1 if d>0 else -1
            def world(s):
                w=s*sign_d*W
                e=scale(s*eta/rnorm,(-rho,Q(1)))
                u=-e[0]  # common observed y0=y1=0
                v=(-e[1]-rho*u-d*w)/a
                assert add((u,rho*u+a*v+d*w),e)==(0,0)
                assert dot(e,e)==eta*eta and abs(w)<=W
                return v
            vp,vm=world(1),world(-1)
            assert abs(vp-vm)==2*(abs(d)*W+eta*rnorm)/abs(a)
            counts["two_read_minimax_controls"]+=1
        records.append(["evolution",str(rho),str(mu),str(a),str(d)])
    # Exact independent cut-perturbation blocks and finite resolution, scalar fixture.
    for h,b,u,n,dT,dN in itertools.product((-2,0,1),(-1,0,1),(-1,0,Q(1,2)),(-2,0,3),
                                          (Q(0),Q(1,3)),(Q(0),Q(2,3))):
        val=h*u+b*n
        r1=dT*abs(u);r2=dN*abs(n)
        at,an=cancel_scalar(val,r1,r2)
        et=at/u if u else Q(0);en=an/n if n else Q(0)
        assert abs(et)<=dT and abs(en)<=dN
        assert abs((h+et)*u+(b+en)*n)==max0(abs(val)-r1-r2)
        counts["sector_pointwise_controls"]+=1
    for h,tau,RN,dT,dN,eta in itertools.product((Q(1),Q(-2)),(Q(1,4),Q(1)),
            (Q(0),Q(1),Q(3)),(Q(0),Q(1,2),Q(2)),(Q(0),Q(1,10),Q(1)),(Q(0),Q(1,20),Q(1))):
        # K target radius 1; minimizing difference tau and nuisance 2 RN.
        margin=max0((abs(h)-dT)*tau-2*dN*RN)
        e1,e2=cancel_scalar(h*tau,dT*tau,2*dN*RN)
        v=h*tau+e1+e2
        assert abs(v)==margin
        # Direct lower bound over a rational grid of all larger target separations.
        for u in (tau,(tau+2)/2,Q(2)):
            for n in (-2*RN,Q(0),2*RN):
                assert max0(abs(h*u)-dT*abs(u)-dN*abs(n))>=margin
        if margin<=2*eta:
            assert abs(v/2)<=eta  # midpoint feasible in both closed balls
        else:
            assert margin-2*eta>0
        counts["sector_margin_controls"]+=1
    # Individually injective gains, competing source hypotheses still collide.
    for d in (Q(1,8),Q(1,4),Q(1,2)):
        x,xp=Q(1),1-d
        assert (1-d)*x==xp and x!=xp and 1-d>0
        counts["uncalibrated_collision_controls"]+=1
    # Nonlinear packet with target fibres; input set finite, metric |u-u'|, s=1.
    for b,c in itertools.product((Q(1),Q(2),Q(-3)),(Q(0),Q(1,10),Q(1,4))):
        world=list(itertools.product((-2,-1,1,2),(-1,1)))
        H={z:b*(z[0]**3)+c*z[1] for z in world}
        pairs=[(x,y) for x,y in itertools.combinations(world,2) if x[0]!=y[0]]
        x,y=min(pairs,key=lambda p:abs(H[p[0]]-H[p[1]])/abs(p[0][0]-p[1][0]))
        diff=H[x]-H[y]; r=abs(x[0]-y[0]); gamma=abs(diff)/r
        E={z:-diff*abs(z[0]-y[0])/r for z in world}
        assert H[x]+E[x]==H[y]+E[y]
        assert max(abs(E[z]-E[w])/abs(z[0]-w[0]) for z,w in pairs)==gamma
        assert all(E[z]==E[w] for z,w in itertools.combinations(world,2) if z[0]==w[0])
        counts["metric_extension_controls"]+=1
    # Retained-source last-cut perturbation of the actual RD03 unit map.
    def cut(v):
        u=Q(0)
        path=[u]
        for _ in range(3):
            u,v=u+v*v,v+u*u
            path.append(u)
        return path
    for v,delta,eta in itertools.product((Q(1,100),Q(1,10),Q(1,4),Q(1,2),Q(1)),
                               (Q(0),Q(1,10000),Q(1,10),Q(2)),(Q(0),Q(1,1000),Q(1,10))):
        plus,minus=cut(v),cut(-v)
        assert plus[:3]==minus[:3] and plus[3]-minus[3]==4*v**5
        e=-min(delta,2*v**4)
        plus[-1]+=e*v;minus[-1]-=e*v
        margin=max0(4*v**5-2*delta*v)
        assert abs(plus[-1]-minus[-1])==margin and abs(e)<=delta
        assert (margin==0)==(2*v**4<=delta)
        if margin<=2*eta:assert abs(plus[-1]-(plus[-1]+minus[-1])/2)<=eta
        counts["calibration_scale_controls"]+=1
    # Finite binary action tables: every possible 3-query, 4-world table.
    # Independent structural oracle below (distinct signatures and balanced split).
    wins=0; fixed_hist={}; adaptive_hist={}
    for bits in itertools.product((0,1),repeat=12):
        table=tuple(tuple(Q(v) for v in bits[i:i+4]) for i in range(0,12,4))
        targets=(0,1,2,3); signatures=set(zip(*table))
        result=adaptive(table,targets,Q(1,4))
        oracle=None if len(signatures)<4 else (2 if any(sum(a)==2 for a in table) else 3)
        assert result==oracle
        f=fixed(table,targets,Q(1,4))
        assert (f is None)==(result is None)
        if result is not None:
            assert f>=result
            wins+=int(f>result)
        fixed_hist[str(f)]=fixed_hist.get(str(f),0)+1
        adaptive_hist[str(result)]=adaptive_hist.get(str(result),0)+1
        counts["adaptive_binary_tables"]+=1
        assert adaptive(table,targets,Q(1,2)) is None
        counts["adaptive_noise_failures"]+=1
    example=tuple(tuple(Q(x) for x in a) for a in ((0,0,1,1),(1,0,0,0),(0,0,1,0)))
    assert adaptive(example,(0,1,2,3),Q(1,4))==2 and fixed(example,(0,1,2,3),Q(1,4))==3
    # Persistent source sign, first read x*s then calibration s.
    worlds=tuple(itertools.product((-1,1),repeat=2))
    calibration=(tuple(Q(x*s) for x,s in worlds),tuple(Q(s) for x,s in worlds))
    target=tuple(x for x,s in worlds)
    assert adaptive(calibration,target,Q(1,4))==2
    assert fixed(calibration[:1],target,Q(1,4)) is None
    counts["adaptive_persistence_controls"]+=1
    return {"status":"PASS","runtime":"Python 3.12 exact Fraction",
            "counts":counts,"adaptive_table_summary":{"strict_adaptive_wins":wins,
                      "fixed_depth_histogram":fixed_hist,"adaptive_depth_histogram":adaptive_hist},
            "scope":"Finite exact witnesses, distinct from written universal proofs",
            "fixture_digest":hashlib.sha256(json.dumps(records,separators=(",",":")).encode()).hexdigest(),
            "source_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                             for p in ("THEOREM.md","verify.py")}}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument("--write",action="store_true");a.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=json.dumps(run(),indent=2,sort_keys=True)+"\n";path=ROOT/"result.json"
    if args.write:path.write_text(data)
    else:assert path.read_text()==data,"replay mismatch"
    print(data,end="")
