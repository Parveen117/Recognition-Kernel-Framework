"""Finite rational coefficient controls for RD04 analytic extension/leakage."""
from __future__ import annotations
import argparse, hashlib, itertools, json, sys
from fractions import Fraction as Q
from pathlib import Path

if sys.version_info[:2]!=(3,12): raise RuntimeError("Python 3.12 only")
ROOT=Path(__file__).resolve().parent

def add(*ps):
    ans={}
    for p in ps:
        for k,v in p.items(): ans[k]=ans.get(k,Q(0))+v
    return {k:v for k,v in ans.items() if v}

def scale(p,c): return {k:v*c for k,v in p.items() if v*c}
def mul(p,r,n):
    ans={}
    for j,x in p.items():
        for k,y in r.items():
            if j+k<=n: ans[j+k]=ans.get(j+k,Q(0))+x*y
    return {k:v for k,v in ans.items() if v}
def power(p,m,n):
    out={0:Q(1)}
    for _ in range(m):out=mul(out,p,n)
    return out

def run():
    families=leaks=blind=0
    rows=[]
    for rho,a,b,q,m in itertools.product((Q(1,2),Q(1),Q(2)),
                                      (Q(-2),Q(1,2)),(Q(-1,3),Q(2)),
                                      (2,4,6),(2,3,4)):
        N=q*(m+1)-1;n=N+3
        # higher terms in both channels; g not necessarily even.
        def f(x):return add(scale(power(x,q,n),a),scale(power(x,q+2,n),Q(3,7)))
        def g(x):return add(scale(power(x,m,n),b),scale(power(x,m+1,n),Q(-2,5)))
        def trajectory(sign):
            x,y={}, {1:Q(sign)}
            obs=[x]
            for _ in range(3):
                x,y=add(scale(x,rho),f(y)),add(scale(y,1/rho),g(x))
                obs.append(x)
            return obs
        P,M=trajectory(1),trajectory(-1)
        assert P[:3]==M[:3]
        d=add(P[3],scale(M[3],-1))
        expected=2*q*b*a**(m+1)*rho**(-2*(q-1))
        assert min(d)==N and d[N]==expected
        families+=1
        # Exact sign-blind axis spectra: J=[[rho,s],[0,1/rho]].
        # determinant=1, squared singular trace=rho²+rho^-²+s².
        for v in (Q(1,5),Q(2,3)):
            fp=lambda x:q*a*x**(q-1)+(q+2)*Q(3,7)*x**(q+1)
            assert fp(v)==-fp(-v)
            assert rho*rho+1/(rho*rho)+fp(v)**2==rho*rho+1/(rho*rho)+fp(-v)**2
            blind+=1
        for p,e in itertools.product((1,3,5),(Q(1,1000),Q(-2,17))):
            fplus=add(f({1:Q(1)}),{p:e})
            fminus=add(f({1:Q(-1)}),{p:-e})
            assert add(fplus,scale(fminus,-1))=={p:2*e}
            # The upper-right tangent changes only for p=1.
            # Trace/det and thus characteristic polynomial do not.
            tangent=e if p==1 else 0
            matrix=((rho,tangent),(0,1/rho))
            trace=matrix[0][0]+matrix[1][1]
            det=matrix[0][0]*matrix[1][1]-matrix[0][1]*matrix[1][0]
            assert (trace,det)==(rho+1/rho,1)
            leaks+=1
        rows.append([str(rho),str(a),str(b),q,m,N,str(expected)])
    return {"status":"PASS","scope":"Finite rational Taylor controls for written local theorem",
            "analytic_polynomial_extensions":families,"perturbation_controls":leaks,
            "axis_singular_controls":blind,"fixture_digest":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),
            "source_sha256":{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ("THEOREM.md","exact.py")}}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true")
    g.add_argument("--check",action="store_true")
    a=p.parse_args(); data=json.dumps(run(),sort_keys=True,indent=2)+"\n"; path=ROOT/"exact_result.json"
    if a.write:path.write_text(data)
    else:assert path.read_text()==data
    print(data,end="")
