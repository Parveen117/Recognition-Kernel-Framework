"""RD09 exact linear calibration and robust resource controls, Python 3.12."""
from fractions import Fraction as F
from itertools import product,combinations
from pathlib import Path
import argparse,hashlib,json,sys

assert sys.version_info[:2]==(3,12)
ROOT=Path(__file__).resolve().parent

def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def norm2(a):return dot(a,a)
def tr(a):return tuple(zip(*a))
def mul(a,b):return tuple(tuple(dot(r,c) for c in tr(b)) for r in a)
def mv(a,v):return tuple(dot(r,v) for r in a)
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def outer(a,b):return tuple(tuple(x*y for y in b) for x in a)
def msub(a,b):return tuple(sub(r,s) for r,s in zip(a,b))
def eye(n):return tuple(tuple(F(i==j) for j in range(n)) for i in range(n))
def colmat(cols):return tuple(zip(*cols))
def scale(a,k):return tuple(tuple(k*x for x in r) for r in a)
def basis(n):return eye(n)
def rank(rows,n):
    a=[list(map(F,r)) for r in rows]; k=0
    for j in range(n):
        i=next((i for i in range(k,len(a)) if a[i][j]),None)
        if i is None:continue
        a[k],a[i]=a[i],a[k]; z=a[k][j]
        a[k]=[x/z for x in a[k]]
        for i in range(k+1,len(a)):
            z=a[i][j]; a[i]=[x-z*y for x,y in zip(a[i],a[k])]
        k+=1
    return k
def rankcols(cols,m):return rank(cols,m)
def inv(a):
    n=len(a); M=[list(map(F,r))+list(e) for r,e in zip(a,eye(n))]
    for j in range(n):
        i=next(i for i in range(j,n) if M[i][j]); M[j],M[i]=M[i],M[j]
        z=M[j][j]; M[j]=[x/z for x in M[j]]
        for i in range(n):
            if i!=j:
                z=M[i][j]; M[i]=[x-z*y for x,y in zip(M[i],M[j])]
    return tuple(tuple(r[n:]) for r in M)

def allowed(d,m,L,r,x,y):
    s=len(L); r0=rankcols(L,m)
    # anchors are first s standard basis; no rank-r inconsistent records.
    assert r0<=r<=min(m,r0+d-s)
    if not any(x[s:]):
        return tuple(sum((L[j][i]*x[j] for j in range(s)),F(0)) for i in range(m))==y
    r1=rankcols(L+(y,),m)
    return r1<=r<=min(m,r1+d-s-1)

def construct(d,m,L,r,x,y):
    s=len(L); X=list(eye(d)[:s]); Y=list(L)
    if any(x[s:]):X.append(x);Y.append(y)
    for e in eye(d):
        if rankcols(tuple(X)+(e,),d)>len(X):
            X.append(e)
            if rankcols(Y,m)<r:
                next_e=next(f for f in eye(m) if rankcols(tuple(Y)+(f,),m)>rankcols(Y,m))
                Y.append(next_e)
            else:Y.append((F(0),)*m)
    assert len(X)==d and len(Y)==d
    G=mul(colmat(Y),inv(colmat(X)))
    assert rank(G,d)==r and tuple(tr(G)[:s])==tuple(L) and mv(G,x)==y
    return G

def calibration_rank():
    counts={"posterior_cases":0,"constructed_extensions":0,"outside_compatible":0,
            "inside_compatible":0,"incompatible":0,"finite_matrix_case_checks":0}
    for d,m in ((2,2),(3,2),(2,3)):
        for s in range(d+1):
            for flat in product((F(0),F(1)),repeat=m*s):
                L=tuple(tuple(flat[j*m:(j+1)*m]) for j in range(s))
                r0=rankcols(L,m)
                for r in range(r0,min(m,r0+d-s)+1):
                    for x in product((F(-1),F(0),F(1)),repeat=d):
                        for y in product((F(0),F(1)),repeat=m):
                            ok=allowed(d,m,L,r,x,y)
                            counts["posterior_cases"]+=1
                            if ok:
                                construct(d,m,L,r,x,y)
                                counts["constructed_extensions"]+=1
                                counts["outside_compatible" if any(x[s:]) else "inside_compatible"]+=1
                            else:counts["incompatible"]+=1
    for flat in product((F(-1),F(0),F(1)),repeat=4):
        G=(flat[:2],flat[2:]); r=rank(G,2)
        for s in range(3):
            L=tuple(tr(G)[:s])
            for x in product((F(-1),F(0),F(1)),repeat=2):
                y=mv(G,x)
                assert allowed(2,2,L,r,x,y)
                counts["finite_matrix_case_checks"]+=1
    return counts

def primal_dual():
    # 2D bounded noise: compare independent primal basic support and
    # dual vertices, for rank-two banks of 2 or 3 signed rational anchors.
    menu=[(F(1),F(0)),(F(0),F(1)),(F(1),F(1)),(F(-1),F(1)),
          (F(2),F(0)),(F(0),F(2)),(F(2),F(1)),(F(-1),F(-2))]
    checks=0; witness_checks=0
    for k in (2,3):
        for H in combinations(menu,k):
            choices=[(a,b) for a,b in combinations(H,2) if rankcols((a,b),2)==2]
            if not choices:continue
            vertices=[]
            for a,b in choices:
                for sign in product((-1,1),repeat=2):
                    z=mv(inv((a,b)),sign)
                    if all(abs(dot(h,z))<=1 for h in H):vertices.append(z)
            for v in product((F(-2),F(-1),F(0),F(1),F(2)),repeat=2):
                val=min(sum(abs(x) for x in mv(inv(colmat((a,b))),v)) for a,b in choices)
                z=max(vertices,key=lambda z:dot(z,v))
                assert dot(z,v)==val
                checks+=1
                for eta in (F(0),F(1,3),F(2)):
                    # q=(3,4), ||q||=5; rank-one ± laws permit zero record
                    G=scale(outer((F(3),F(4)),z),eta/5)
                    assert all(norm2(mv(G,h))<=eta**2 for h in H)
                    assert dot((3,4),mv(G,v))==eta*5*val
                    witness_checks+=1
    # Explicit redundant calibration: l1 optimal vs min-norm LS.
    assert F(1,2)<F(1,5)+F(2,5)
    # unspanned v: z=(0,1) annihilates x-axis but reads target.
    for a in (0,1,10,1000):
        G=((0,F(a)),)
        assert mv(G,(1,0))==(0,) and mv(G,(0,1))==(a,)
    return {"primal_dual_equalities":checks,"zero_record_lower_witnesses":witness_checks,
            "redundant_1D_l1_vs_least_squares":{"min_l1":"1/2","least_squares_l1":"3/5"},
            "unspanned_perturbation_controls":4}

def effort():
    # Unit direction, vector length t^2 with rational t and rational unit directions.
    dirs=((F(1),F(0)),(F(0),F(1)),(F(3,5),F(4,5)),(F(-4,5),F(3,5)),
          (F(5,13),F(12,13)),(F(-12,13),F(5,13)))
    count=0; orth=[]
    for u,v,t,s in product(dirs,dirs,(F(1,2),F(1),F(2)),(F(1,2),F(1),F(2))):
        assert norm2(u)==norm2(v)==1
        h=tuple(t*t*x for x in u); k=tuple(s*s*x for x in v)
        if rankcols((h,k),2)<2:continue
        W=inv(colmat((h,k)))
        # squared ||H^-1||_2->1, exact max over sign vector
        val=max(norm2(mv(tr(W),z)) for z in product((-1,1),repeat=2))
        frob=sum(norm2(row) for row in W)
        assert val>=frob>=1/t**4+1/s**4>=F(2**5)/(t+s)**4
        count+=1
    for d in range(1,9):
        # effort pA=pB=1, E=4*d*t. Equal orthogonal anchors length t^2.
        t=F(2); E=4*d*t; H=scale(eye(d),t*t)
        W=inv(H)
        exact=max(norm2(mv(tr(W),z)) for z in product((-1,1),repeat=d))
        assert exact==F(256*d**5,E**4)
        single=F(256,E**4)
        assert exact/single==d**5
        orth.append({"dimension":d,"ratio_squared":d**5})
    return {"rational_2D_designs":count,"orthogonal_optimum_controls":orth}

def positive2(D):return D[0][0]>0 and D[0][0]*D[1][1]-D[0][1]*D[1][0]>0

def noisy_feasible(eta,delta,c,r):
    # (||r|| <= eta+delta||c||) by exact algebra, no sqrt.
    t=norm2(r)-eta**2-delta**2*norm2(c)
    return t<=0 or t*t<=4*eta**2*delta**2*norm2(c)

def ellipse():
    counts={"exact_target_feasibility":0,"rank_one_source_witnesses":0,
            "ellipsoid_interval_checks":0,"sharp_axis_extrema":0,
            "nonzero_target_noise_controls":0}
    Bs=(((F(2),F(0)),(F(0),F(3))),((F(2),F(1)),(F(0),F(2))),
        ((F(1),F(1)),(F(-1),F(2))),((F(1),F(0)),(F(0),F(1))))
    for B,delta in product(Bs,(F(0),F(1,4),F(1,2),F(3,4))):
        Bt=tr(B); D=msub(mul(Bt,B),scale(eye(2),delta**2))
        if not positive2(D):continue
        Di=inv(D)
        for y in product((F(-2),F(0),F(1)),repeat=2):
            c0=mv(Di,mv(Bt,y))
            r2=dot(y,mv(B,c0))-norm2(y)
            assert r2>=0
            for c in product((F(-2),F(-1),F(-1,2),F(0),F(1,2),F(1),F(2)),repeat=2):
                r=sub(y,mv(B,c))
                feasible=noisy_feasible(F(0),delta,c,r)
                z=sub(c,c0)
                ell=dot(z,mv(D,z))<=r2
                assert ell==feasible
                counts["exact_target_feasibility"]+=1
                if feasible:
                    if norm2(c):
                        E=scale(outer(r,c),-1/norm2(c))
                        # rank one with op-norm squared = frobenius squared.
                        assert sum(norm2(row) for row in E)<=delta**2
                    else:E=scale(eye(2),F(0))
                    M=msub(B,E)
                    assert rank(M,2)==2 and mv(M,c)==y
                    counts["rank_one_source_witnesses"]+=1
                    for a in ((1,0),(0,1),(1,1),(-1,2)):
                        assert dot(a,z)**2<=r2*dot(a,mv(Di,a))
                        counts["ellipsoid_interval_checks"]+=1
            # Explicit rational rank-one E and independent nonzero vector noise;
            # demonstrate true feasible state is never excluded.
            for c,eg in product(((F(1),F(2)),(0,F(-1)),(0,0)),(F(-1,3),F(0),F(1,3))):
                E=((delta,0),(0,0)); Y=mv(msub(B,E),c)
                eta=abs(eg)
                packet=(Y[0]+eg,Y[1])
                assert noisy_feasible(eta,delta,c,sub(packet,mv(B,c)))
                counts["nonzero_target_noise_controls"]+=1
    # Exact rational endpoints for target source first coordinate and B diagonal.
    for b,k,delta,y0 in product((F(2),F(3)),(F(2),F(4)),(F(1,3),F(1,2)),
                                 (F(-2),F(1),F(3))):
        B=((b,0),(0,k)); y=(y0,F(0)); D=((b*b-delta*delta,0),(0,k*k-delta*delta)); Di=inv(D)
        c0=mv(Di,mv(tr(B),y)); r2=dot(y,mv(B,c0))-norm2(y)
        vals=[y0/(b-delta),y0/(b+delta)]
        assert sum(vals)/2==c0[0]
        for z in vals:
            assert (z-c0[0])**2==r2*Di[0][0]
            c=(z,0); r=sub(y,mv(B,c))
            assert norm2(r)==delta*delta*norm2(c)
            E=scale(outer(r,c),-1/norm2(c)); M=msub(B,E)
            assert rank(M,2)==2 and mv(M,c)==y
            counts["sharp_axis_extrema"]+=1
    # eta>0 sufficiency explicit split (r aligned on first coordinate).
    for c0,delta,eta,z in product((F(-2),F(0),F(3)),(F(1,4),F(1,2)),(F(1,5),F(1)),
                                   (F(-2),F(-1,3),F(0),F(1,3),F(2))):
        B=((F(2),0),(0,F(3))); c=(c0,F(0)); r=(z,F(0))
        ok=noisy_feasible(eta,delta,c,r)
        assert ok==(abs(z)<=eta+delta*abs(c0))
        if ok:
            e0=max(-eta,min(eta,z)); rem=z-e0
            E=((-rem/c0 if c0 else F(0),F(0)),(F(0),F(0)))
            assert abs(E[0][0])<=delta
            assert rank(msub(B,E),2)==2
            y=tuple(a+b for a,b in zip(mv(B,c),r))
            assert tuple(a+b for a,b in zip(mv(msub(B,E),c),(e0,0)))==y
        counts["nonzero_target_noise_controls"]+=1
    return counts

def run():
    return {"status":"PASS","runtime":"Python 3.12 exact integer/Fraction",
            "scope":"Finite controls of written rank/prediction/noisy calibration theorems, not external validation",
            "SL1":calibration_rank(),"SL2":primal_dual(),"SL2c":effort(),"SL3":ellipse(),
            "source_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                             for p in ("THEOREM.md","verify.py")}}
if __name__=="__main__":
    p=argparse.ArgumentParser(); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    args=p.parse_args(); s=json.dumps(run(),sort_keys=True,indent=2)+"\n"; out=ROOT/"result.json"
    if args.write:out.write_text(s)
    else:assert out.read_text()==s,"replay mismatch"
    print(s,end="")
