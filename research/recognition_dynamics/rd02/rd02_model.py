"""Factored shared-embedding modular-addition model (NumPy, Python 3.12).
Inspired by the architecture in Google PAIR's grokking explorable.
No built-in Fourier basis or modular addition operation in the network.
"""
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[name]="1"
import numpy as np
import math
import sys

P=31
D=24
H=48
LR=.006
FRACTION=.45
DIAG_FRACTION=.25
SHIFTS=(1,2,5)

def runtime():
    if sys.version_info[:2]!=(3,12): raise RuntimeError("Python 3.12 required")

def dataset(seed,p=P,fraction=FRACTION):
    xy=np.array([(a,b) for a in range(p) for b in range(a,p)],dtype=int)
    ids=np.random.default_rng(33000+seed).permutation(len(xy))
    n=int(len(xy)*fraction);m=int(len(xy)*DIAG_FRACTION)
    tr,di,te=map(np.sort,np.split(ids,[n,n+m]))
    y=xy.sum(1)%p
    lookup={tuple(ab):i for i,ab in enumerate(xy.tolist())}
    diag=set(di.tolist()); edges=set()
    for i in di:
        a,b=xy[i]
        for r in SHIFTS:
            for aa,bb in (((a+r)%p,b),(a,(b+r)%p)):
                j=lookup[tuple(sorted((aa,bb)))]
                if j in diag:edges.add((int(i),int(j),r))
    e=np.array(sorted(edges),int)
    assert len(e)>0 and set(e[:,:2].ravel()).issubset(diag)
    assert all((y[j]-y[i])%p==r for i,j,r in e)
    return xy,y,tr,di,te,e

def init(seed,p=P,d=D,h=H):
    rng=np.random.default_rng(43000+seed)
    return {"E":rng.normal(0,0.4,(p,d)),
            "A":rng.normal(0,1/math.sqrt(d),(d,h)),
            "B":rng.normal(0,1/math.sqrt(h),(h,d))}

def forward(w,xy,act="relu",cache=False):
    x=w["E"][xy[:,0]]+w["E"][xy[:,1]]
    z=x@w["A"]
    h=np.maximum(z,0) if act=="relu" else z*z
    q=h@w["B"]
    logits=q@w["E"].T
    shifted=logits-logits.max(axis=1,keepdims=True)
    prob=np.exp(shifted); prob/=prob.sum(axis=1,keepdims=True)
    return (prob,(x,z,h,q,logits)) if cache else prob

def gradient(w,xy,y,act="relu"):
    prob,(x,z,h,q,logits)=forward(w,xy,act,True)
    loss=-float(np.log(np.maximum(prob[np.arange(len(y)),y],1e-300)).mean())
    dl=prob.copy(); dl[np.arange(len(y)),y]-=1;dl/=len(y)
    dq=dl@w["E"];gB=h.T@dq
    dz=(dq@w["B"].T)*((z>0) if act=="relu" else 2*z)
    gA=x.T@dz; dx=dz@w["A"].T
    gE=dl.T@q
    # Each occurrence is retained, including two occurrences of a=b.
    np.add.at(gE,xy[:,0],dx);np.add.at(gE,xy[:,1],dx)
    return loss,{"E":gE,"A":gA,"B":gB}

def train_step(w,m,v,xy,y,step,decay,act,lr=LR):
    _,g=gradient(w,xy,y,act)
    for k in w:
        m[k]=.9*m[k]+.1*g[k];v[k]=.999*v[k]+.001*g[k]*g[k]
        w[k]*=1-lr*decay
        w[k]-=lr*(m[k]/(1-.9**step))/(np.sqrt(v[k]/(1-.999**step))+1e-8)

def metrics(prob,y):
    return float((prob.argmax(1)==y).mean()),float(-np.log(np.maximum(prob[np.arange(len(y)),y],1e-300)).mean()),float(-(prob*np.log(np.maximum(prob,1e-300))).sum(1).mean())

def run_calibration(seed,decay,act,steps=12000,interval=200):
    xy,y,tr,di,te,e=dataset(seed)
    w=init(seed);m={k:np.zeros_like(v) for k,v in w.items()};v={k:np.zeros_like(x) for k,x in w.items()}
    rows=[]
    def check(step):
        tracc,trce,_=metrics(forward(w,xy[tr],act),y[tr])
        diacc,dice,_=metrics(forward(w,xy[di],act),y[di])
        rows.append([step,tracc,diacc,trce,dice])
    check(0)
    for t in range(1,steps+1):
        train_step(w,m,v,xy[tr],y[tr],t,decay,act)
        if t%interval==0:check(t)
    return rows
