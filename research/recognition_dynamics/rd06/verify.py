"""RD06 exact weighted observer and robust coverage fixtures; Python 3.12."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path

if sys.version_info[:2]!=(3,12): raise RuntimeError("Python 3.12 only")
ROOT=Path(__file__).resolve().parent
INF=10**9


def bits(s):
    return tuple(i for i in range(s.bit_length()) if s>>i&1)


def maximal(sets):
    return frozenset(x for x in sets if not any(x!=y and x&y==x for y in sets))


def pair_counts(labels):
    n=len(labels)
    pairs=[(i,j) for i,j in itertools.combinations(range(n),2) if labels[i]!=labels[j]]
    return [sum((S>>i&1) and (S>>j&1) for i,j in pairs) for S in range(1<<n)]


def binary_sweep():
    """Complete ordered 4-world/3-binary-cut tables, two target maps, three costs."""
    records=[]
    counts={}
    N=16; full=15
    for labels in ((0,1,2,3),(0,0,1,1)):
        key="distinct" if len(set(labels))==4 else "two_targets"
        p=pair_counts(labels); wc=[s.bit_count() for s in range(N)]
        hist={"instances":0,"recoverable":0,"adaptive_strict_fixed":0,
              "adaptive_strict_pair_greedy":0,"adaptive_strict_world_greedy":0,
              "pair_greedy_strict_world_greedy":0,"world_greedy_strict_pair_greedy":0,
              "max_fixed_regret":0,"max_pair_regret":0,"max_world_regret":0}
        witness={}
        pairs=tuple((i,j) for i,j in itertools.combinations(range(4),2) if labels[i]!=labels[j])
        all_edges=(1<<len(pairs))-1
        for masks in itertools.product(range(N),repeat=3):
            cuts=[[ (a,S&mask,S&(~mask)&full) for a,mask in enumerate(masks)
                    if S&mask and S&(~mask)&full] for S in range(N)]
            edges=[sum(1<<k for k,(i,j) in enumerate(pairs)
                       if ((mask>>i)&1)!=((mask>>j)&1)) for mask in masks]
            covers=[]
            for bank in range(1,8):
                covered=0
                for a in bits(bank):covered|=edges[a]
                if covered==all_edges:covers.append(bits(bank))
            for c in itertools.product((1,2,3),repeat=3):
                hist["instances"]+=1
                # Fixed pair-cover cost is independent oracle for recoverability.
                fixed=min((sum(c[a] for a in bank) for bank in covers),default=INF)
                dp=[0]*N; gp=[0]*N; gw=[0]*N
                for S in range(1,N):
                    if not p[S]:continue
                    options=cuts[S]
                    if not options:
                        dp[S]=gp[S]=gw[S]=INF;continue
                    dp[S]=min(INF,min(c[a]+max(dp[l],dp[r]) for a,l,r in options))
                    def greedy(metric,vals):
                        best=None; bg=0; bc=1
                        for a,l,r in options:
                            gain=metric[S]-max(metric[l],metric[r]); cost=c[a]
                            if best is None or gain*bc>bg*cost or (gain*bc==bg*cost and (cost,a)<(bc,best[0])):
                                best=(a,l,r);bg=gain;bc=cost
                        a,l,r=best
                        return min(INF,c[a]+max(vals[l],vals[r]))
                    gp[S]=greedy(p,gp);gw[S]=greedy(wc,gw)
                v,vg,vw=dp[full],gp[full],gw[full]
                assert (fixed==INF)==(v==INF)
                assert (vg==INF)==(v==INF)==(vw==INF)
                if v==INF:continue
                hist["recoverable"]+=1
                assert v<=fixed and v<=vg and v<=vw
                for name,cost in (("fixed",fixed),("pair_greedy",vg),("world_greedy",vw)):
                    if v<cost:hist["adaptive_strict_"+name]+=1
                hist["pair_greedy_strict_world_greedy"]+=int(vg<vw)
                hist["world_greedy_strict_pair_greedy"]+=int(vw<vg)
                for n,cost in (("fixed",fixed),("pair",vg),("world",vw)):
                    if cost-v>hist["max_"+n+"_regret"]:
                        hist["max_"+n+"_regret"]=cost-v
                        witness[n]={"masks":masks,"costs":c,"optimal":v,
                                    "fixed":fixed,"pair_greedy":vg,"world_greedy":vw}
        counts[key]={**hist,"maximum_regret_witnesses":witness}
        records.append([key,hist])
    return counts,records


class Model:
    def __init__(self, labels,table,cost,eta):
        self.labels=tuple(labels);self.n=len(labels);self.table=tuple(tuple(Q(x) for x in a) for a in table)
        self.cost=tuple(cost);self.eta=Q(eta);self.full=(1<<self.n)-1
    @lru_cache(None)
    def pairs(self,S):
        return sum(self.labels[i]!=self.labels[j] for i,j in itertools.combinations(bits(S),2))
    @lru_cache(None)
    def branches(self,S,a):
        v=self.table[a];I=bits(S)
        bounds=sorted({v[i]+sign*self.eta for sign in (-1,1) for i in I})
        reps=bounds+[(x+y)/2 for x,y in zip(bounds,bounds[1:])]
        return tuple(sorted({m for y in reps if (m:=sum(1<<i for i in I if abs(y-v[i])<=self.eta))}))
    def strict(self,S):
        return [(a,self.branches(S,a)) for a in range(len(self.cost)) if S not in self.branches(S,a)]
    @lru_cache(None)
    def minimum(self,S):
        if not self.pairs(S):return 0
        return min(INF,min((self.cost[a]+max(self.minimum(T) for T in bs)
                            for a,bs in self.strict(S)),default=INF))
    def fixed(self,S):
        return min((sum(self.cost[a] for a in bank)
                    for k in range(len(self.cost)+1)
                    for bank in itertools.combinations(range(len(self.cost)),k)
                    if all(self.labels[i]==self.labels[j] or any(abs(self.table[a][i]-self.table[a][j])>2*self.eta
                               for a in bank) for i,j in itertools.combinations(bits(S),2))),default=INF)
    @lru_cache(None)
    def greedy(self,S):
        if not self.pairs(S):return 0
        options=self.strict(S)
        if not options:return INF
        a,bs=max(options,key=lambda item:(Q(self.pairs(S)-max(self.pairs(T) for T in item[1]),self.cost[item[0]]),
                                          -self.cost[item[0]],-item[0]))
        return min(INF,self.cost[a]+max(self.greedy(T) for T in bs))
    @lru_cache(None)
    def refuse_loss(self,S,lam):
        if not self.pairs(S):return 0
        return min(lam,min((self.cost[a]+max(self.refuse_loss(T,lam) for T in bs)
                           for a,bs in self.strict(S)),default=INF))
    @lru_cache(None)
    def frontier(self,S,B):
        if not self.pairs(S):return frozenset((S,))
        plans={0}
        for a,bs in self.strict(S):
            c=self.cost[a]
            if c>B:continue
            for gs in itertools.product(*(self.frontier(T,B-c) for T in bs)):
                failure=0
                for T,g in zip(bs,gs):failure|=T & ~g
                plans.add(S & ~failure)
        return maximal(plans)
    @lru_cache(None)
    def brute(self,S,B):
        # Unpruned, including actions permitting full S and explicit refusal on any leaf.
        plans={0}
        if not self.pairs(S):plans.add(S)
        else:
            for a,c in enumerate(self.cost):
                if c>B:continue
                bs=self.branches(S,a)
                for gs in itertools.product(*(self.brute(T,B-c) for T in bs)):
                    covered=S
                    for T,g in zip(bs,gs):
                        # independently intersect "incompatible or guaranteed" events
                        covered &= ((S^T)|g)
                    plans.add(covered)
        return frozenset(plans)
    @lru_cache(None)
    def protect(self,S,T,B):
        """Independent feasibility formulation: protect designated subset under all replies."""
        if not T or not self.pairs(S):return True
        return any(c<=B and all(self.protect(U,T&U,B-c)
                               for U in self.branches(S,a) if U&T)
                   for a,c in enumerate(self.cost))
    def clear(self):
        for name in ("pairs","branches","minimum","greedy","refuse_loss","frontier","brute","protect"):
            getattr(self,name).cache_clear()


def checks():
    t=Model(range(4),((0,0,1,1),(1,0,0,0),(0,0,1,0)),(2,1,1),Q(1,4))
    assert (t.minimum(t.full),t.fixed(t.full),t.greedy(t.full))==(3,4,4)
    coverage=[max(g.bit_count() for g in t.frontier(t.full,b)) for b in range(4)]
    assert coverage==[0,1,2,4]
    assert [t.refuse_loss(t.full,l) for l in range(6)]==[0,1,2,3,3,3]
    t.clear()
    duplicates=[]
    for M in (1,4,5,8):
        ids=(0,)*M+(1,2,3)
        rows=tuple(tuple(a[i] for i in ids) for a in ((0,0,1,1),(1,0,0,0),(0,0,1,0)))
        m=Model(ids,rows,(1,1,1),Q(1,4))
        result=[m.minimum(m.full),m.fixed(m.full),m.greedy(m.full)]
        assert result==([2,3,2] if M==1 else [2,3,3])
        duplicates.append([M,result]);m.clear()
    tri=Model(range(3),((0,Q(4,5),3),),(1,),Q(1,2))
    assert tri.frontier(tri.full,1)==frozenset({4})
    assert tri.minimum(tri.full)==INF
    tri.clear()
    overlap_cases=0; protected_cases=0; refusal_cases=0
    for labels in ((0,1,2),(0,0,1)):
        for vals in itertools.product((Q(0),Q(3,4),Q(3,2)),repeat=6):
            table=(vals[:3],vals[3:]);m=Model(labels,table,(1,2),Q(1,2))
            assert (m.minimum(m.full)==INF)==(m.fixed(m.full)==INF)
            for B in range(4):
                f=m.frontier(m.full,B)
                assert f==maximal(m.brute(m.full,B))
                # independent "designated target-world guarantee" formulation,
                # evaluate all protected subsets, refusing branches that lose them.
                p=maximal({T for T in range(1<<m.n) if m.protect(m.full,T,B)})
                assert p==f
                overlap_cases+=1;protected_cases+=1
            for lam in range(4):
                assert m.refuse_loss(m.full,lam)==min(lam,m.minimum(m.full))
                refusal_cases+=1
            m.clear()
    # Correlated offset counterexample: interval intersections per cut do
    # not imply intersection of joint packets when one shared offset is retained.
    a,b=(0,0),(1,-1)
    assert all(abs(x-y)<=2 for x,y in zip(a,b))
    assert a[0]-a[1]!=b[0]-b[1]
    # Four bits: per-actual-world distinguishing certificate ≤2, policy worst=4.
    worlds=list(itertools.product((0,1),repeat=4))
    target=tuple(int(x[0]*x[1] or x[2]*x[3]) for x in worlds)
    table=tuple(tuple(x[a] for x in worlds) for a in range(4))
    m=Model(target,table,(1,1,1,1),0)
    assert m.minimum(m.full)==m.fixed(m.full)==4
    cert=[]
    for i in range(len(worlds)):
        opposing=[j for j in range(len(worlds)) if target[j]!=target[i]]
        k=min(k for k in range(5) if any(all(any(worlds[i][a]!=worlds[j][a] for a in bank)
                                             for j in opposing)
                                        for bank in itertools.combinations(range(4),k)))
        cert.append(k)
    assert max(cert)==2;m.clear()
    return {"weighted_trap":{"optimal":3,"fixed":4,"greedy":4,"guaranteed_counts_budget_0_to_3":coverage},
            "duplicate_witnesses":duplicates,"overlap_guaranteed_only":"C",
            "overlap_frontier_controls":overlap_cases,"protected_subset_controls":protected_cases,
            "uniform_refusal_controls":refusal_cases,"world_certificate_max":max(cert),
            "two_pair_boolean_policy_cost":4,
            "correlated_offset_witness":"separate overlaps, joint differences distinct"}


def run():
    sweep,records=binary_sweep(); extra=checks()
    return {"status":"PASS","runtime":"Python 3.12 exact integer/Fraction",
            "scope":"Finite exact witnesses; use the separately written proofs under their stated hypotheses",
            "weighted_binary_sweep":sweep,"additional_controls":extra,
            "fixture_digest":hashlib.sha256(json.dumps([records,extra],sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "source_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ("THEOREM.md","verify.py")}}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument("--write",action="store_true");a.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=json.dumps(run(),indent=2,sort_keys=True)+"\n"; path=ROOT/"result.json"
    if args.write:path.write_text(data)
    else:assert path.read_text()==data,"replay mismatch"
    print(data,end="")
