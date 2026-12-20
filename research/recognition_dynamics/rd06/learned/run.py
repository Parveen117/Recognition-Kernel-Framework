"""Trained synthetic cut bank, exact rational interval planning."""
from __future__ import annotations
import os
for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[v] = "1"
import argparse
import itertools
import json
from functools import lru_cache
from pathlib import Path
import numpy as np

assert os.sys.version_info[:2] == (3,12)
SEEDS=(201,202,203)
COST=(1,1,2,2)
LABELS=("selector","calibration","signed_left","signed_right")
ETA=5
F=Path(__file__).parent/"result.json"

def teaching(x):
    g,l,r,s=np.sign(x).T
    return np.stack((g,s,s*l,s*r),axis=1), np.where(g<0,l,r).astype(int)
def gen(rng,n):
    return rng.choice([-1.,1.],(n,4))*rng.uniform(.55,1.35,(n,4))
def forward(par,x):
    w,b,v,c=par
    h=np.tanh(x@w+b)
    y=np.tanh(h@v+c)
    return h,y
def train(seed):
    rng=np.random.default_rng(seed)
    x=gen(rng,4096); t,_=teaching(x)
    par=[rng.normal(0,.4,(4,24)),np.zeros(24),
         rng.normal(0,.3,(24,4)),np.zeros(4)]
    m=[np.zeros_like(a) for a in par]; q=[np.zeros_like(a) for a in par]
    for k in range(1,1401):
        j=rng.integers(0,len(x),128); z=x[j]; target=t[j]
        h,y=forward(par,z)
        d=2*(y-target)*(1-y*y)/y.size
        p=(d@par[2].T)*(1-h*h)
        grads=[z.T@p,p.sum(0),h.T@d,d.sum(0)]
        for i,g in enumerate(grads):
            m[i]=.9*m[i]+.1*g
            q[i]=.999*q[i]+.001*g*g
            par[i]-=.012*(m[i]/(1-.9**k))/(np.sqrt(q[i]/(1-.999**k))+1e-8)
    return par

def rounded(x): return float(round(float(x),8))

class Observer:
    def __init__(self,table,target,eta,initial=None):
        self.table=tuple(tuple(int(y) for y in row) for row in table)
        self.tuple_target=tuple(int(t) for t in target)
        self.eta=int(eta)
        self.all=(1<<len(table))-1 if initial is None else initial
        self.pos=sum(1<<i for i,t in enumerate(target) if t==1)
        self.neg=((1<<len(table))-1)^self.pos

    def pair_count(self,mask):
        return (mask&self.pos).bit_count()*(mask&self.neg).bit_count()

    @lru_cache(None)
    def branches(self, mask, a):
        # Twice the reading in integer units: every interval endpoint and
        # every open inter-endpoint cell represented by its midpoint.
        idx=[i for i in range(len(self.table)) if mask>>i&1]
        endpoints=sorted({2*(self.table[i][a]+e) for i in idx
                          for e in (-self.eta,self.eta)})
        candidates=endpoints+[(x+y)//2 for x,y in zip(endpoints,endpoints[1:])]
        out={self.update(mask,a,y) for y in candidates}
        out.discard(0)
        return tuple(sorted(out))
    def update(self,mask,a,y2):
        return sum(1<<i for i,row in enumerate(self.table)
                   if mask>>i&1 and abs(2*row[a]-y2)<=2*self.eta)
    @lru_cache(None)
    def optimal(self,mask):
        if not mask:return (None,None)
        if self.pair_count(mask)==0: return (0,None)
        best=None
        for a,cost in enumerate(COST):
            b=self.branches(mask,a)
            if mask in b:continue
            vals=[self.optimal(v)[0] for v in b]
            if None in vals:continue
            cand=(cost+max(vals),a)
            if best is None or cand<best:best=cand
        return (None,None) if best is None else best
    @lru_cache(None)
    def greedy(self,mask):
        if not mask:return (None,None)
        old=self.pair_count(mask)
        if old==0:return (0,None)
        scores=[]
        for a,cost in enumerate(COST):
            b=self.branches(mask,a)
            if mask in b:continue
            improvement=old-max(self.pair_count(v) for v in b)
            # exact ratios (cost only 1 or 2)
            scores.append((-improvement*(2//cost),cost,a))
        if not scores:return (None,None)
        a=min(scores)[2]
        vals=[self.greedy(v)[0] for v in self.branches(mask,a)]
        if None in vals:return (None,None)
        return (COST[a]+max(vals),a)
    def fixed(self,mask):
        pairs=[(i,j) for i in range(len(self.table)) for j in range(i+1,len(self.table))
            if mask>>i&1 and mask>>j&1 and self.tuple_target[i]!=self.tuple_target[j]]
        feasible=[]
        for k in range(5):
            for bank in itertools.combinations(range(4),k):
                if all(any(abs(self.table[i][a]-self.table[j][a])>2*self.eta for a in bank)
                       for i,j in pairs):
                    feasible.append((sum(COST[a] for a in bank),bank))
        return min(feasible) if feasible else (None,())
    def trace(self,readings,truth,kind="optimal",budget=None):
        mask=self.all; cost=0
        method=self.optimal if kind=="optimal" else self.greedy
        while mask:
            if self.pair_count(mask)==0:
                pred=1 if mask&self.pos else -1
                return ("correct" if pred==truth else "wrong",cost)
            bound,a=method(mask)
            if bound is None or (budget is not None and bound+cost>budget):
                return ("refuse",cost)
            cost+=COST[a];mask=self.update(mask,a,2*int(readings[a]))
        return ("refuse",cost)
    def audit(self,kind):
        method=self.optimal if kind=="optimal" else self.greedy
        # Branches encode every possible reply since the interval support
        # changes only at listed boundaries. Reachable world identities are
        # exactly the branch mask; posterior labels determine safe commit.
        @lru_cache(None)
        def descend(mask):
            if self.pair_count(mask)==0:return 0,1
            bound,a=method(mask)
            assert bound is not None
            bs=self.branches(mask,a)
            assert all(0<v<mask and (v&mask)==v for v in bs)
            assert mask==sum(1<<i for i in range(len(self.table))
               if any(v>>i&1 for v in bs))
            sub=[descend(v) for v in bs]
            worst=COST[a]+max(v[0] for v in sub)
            assert worst==bound
            return worst,sum(v[1] for v in sub)
        return descend(self.all) if method(self.all)[0] is not None else (None,0)

def trials(observer,reading,target,kind="optimal",budget=None):
    result=[observer.trace(r,t,kind,budget) for r,t in zip(reading,target)]
    counts={tag:sum(x[0]==tag for x in result) for tag in ("correct","wrong","refuse")}
    counts["mean_cost"]=rounded(np.mean([x[1] for x in result]))
    counts["maximum_cost"]=max(x[1] for x in result)
    return counts

def run():
    results=[]
    for seed in SEEDS:
        par=train(seed)
        rng=np.random.default_rng(seed+10000)
        test=gen(rng,1024);ty,_=teaching(test);_,yp=forward(par,test)
        shape=np.repeat(np.array(list(itertools.product((-1.,1.),repeat=4))),2,axis=0)
        code=shape*rng.uniform(.55,1.35,shape.shape)
        ct,target=teaching(code);_,pred=forward(par,code)
        table=np.rint(20*pred).astype(int)
        ideal=(20*ct).astype(int)
        ob=Observer(table,target,ETA)
        miss=Observer(table,target,ETA,sum(1<<i for i,r in enumerate(shape) if r[3]==1))
        badnoise=Observer(table,target,20)
        opt=ob.optimal(ob.all); greedy=ob.greedy(ob.all);f=ob.fixed(ob.all)
        # Confirm the high-noise obstruction and cost-bounded abstention explicitly.
        assert badnoise.optimal(badnoise.all)==(None,None)
        results.append({
            "seed":seed,
            "held_test_sensor_accuracy":rounded(np.mean(np.sign(yp)==ty)),
            "held_test_sensor_rmse":rounded(np.sqrt(np.mean((yp-ty)**2))),
            "held_codebook_sensor_accuracy":rounded(np.mean(np.sign(pred)==ct)),
            "ideal_centers_outside_declared_noise":int(np.sum(abs(table-ideal)>ETA)),
            "table":table.tolist(),"targets":target.tolist(),
            "optimal_cost":opt[0],"optimal_first_action":LABELS[opt[1]] if opt[1] is not None else None,
            "fixed_cost":f[0],"fixed_actions":[LABELS[a] for a in f[1]],
            "greedy_cost":greedy[0],"greedy_first_action":LABELS[greedy[1]] if greedy[1] is not None else None,
            "optimal_exhaustive_audit":list(ob.audit("optimal")),
            "greedy_exhaustive_audit":list(ob.audit("greedy")),
            "modeled_center":trials(ob,table,target),
            "greedy_modeled_center":trials(ob,table,target,"greedy"),
            "budget_3":trials(ob,table,target,budget=3),
            "noise_1":trials(badnoise,table,target),
            "ideal_center_retained_source":trials(ob,ideal,target),
            "ideal_center_wrong_calibration":trials(miss,ideal,target),
        })
    return {"unit":"1/20","noise":".25","action_costs":dict(zip(LABELS,COST)),
            "seeds":results,"scope":"frozen finite quantized learned forward-table planning, not uniform field accuracy"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true")
    args=p.parse_args()
    out=json.dumps(run(),sort_keys=True,indent=2)+"\n"
    if args.check:
        assert F.read_text()==out,"frozen replay mismatch"
        print("PASS learned adaptive sensing replay")
    else:
        F.write_text(out)
        print(out)
