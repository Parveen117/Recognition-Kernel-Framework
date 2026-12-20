"""RD09 target-relative learning of persistent laws: exact finite controls.
Python 3.12, standard library only; no external data, no physical experiment.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path
import argparse, hashlib, json, sys
assert sys.version_info[:2] == (3,12)
ROOT=Path(__file__).resolve().parent

NAMES=("selector","target_product","calibrate_0","calibrate_1")
COST=(1,1,2,2)
ALLQ=(1<<len(NAMES))-1

def worlds(zero=False):
    # g0, g1: one persistent law, s: target context, x: anchored target.
    return tuple(product((-1,1),(-1,1),(0,1),((-1,0,1) if zero else (-1,1))))

def readings(w):
    g0,g1,s,x=w
    return s,(g0,g1)[s]*x,g0,g1

def idxs(M,N):
    return (i for i in range(N) if (M>>i)&1)

def pop(M):return M.bit_count()

class Fixture:
    def __init__(self, W, eta):
        self.W=tuple(W); self.n=len(W); self.full=(1<<self.n)-1
        self.eta=tuple([eta]*len(NAMES)) if not isinstance(eta,tuple) else eta
        self.centers=tuple(readings(w) for w in W)
        self.branch_masks=[]
        # Every closed interval response pattern occurs at an endpoint or
        # in an open elementary interval. Empty patterns are discarded.
        for q in range(len(NAMES)):
            intervals=[(F(c[q])-self.eta[q], F(c[q])+self.eta[q]) for c in self.centers]
            ends=sorted(set(t for pair in intervals for t in pair))
            samples=ends+[(a+b)/2 for a,b in zip(ends,ends[1:])]
            masks=set()
            for y in samples:
                mask=sum(1<<i for i,(lo,hi) in enumerate(intervals) if lo<=y<=hi)
                if mask:masks.add(mask)
            self.branch_masks.append(tuple(sorted(masks)))
        self.labels={
            "target":tuple(w[3] for w in W),
            "law":tuple(w[:2] for w in W),
            "joint":tuple((w[:2],w[3]) for w in W)
        }

    @lru_cache(None)
    def successors(self,M,q):
        return tuple(sorted(set(k&M for k in self.branch_masks[q] if k&M)))

    @lru_cache(None)
    def homogeneous(self,M,goal):
        return len({self.labels[goal][i] for i in idxs(M,self.n)})<=1

    @lru_cache(None)
    def plan(self,M,Q,goal):
        if self.homogeneous(M,goal):return (0,None)
        best=None
        for q in idxs(Q,len(NAMES)):
            S=self.successors(M,q)
            # An unchanged branch offers no worst-case improvement but
            # spending this query may still be useful on other branches;
            # allow all one-use queries rather than making extra assumptions.
            tails=[self.plan(T,Q^(1<<q),goal)[0] for T in S]
            if None in tails:continue
            value=COST[q]+max(tails)
            cand=(value,q)
            if best is None or cand<best:best=cand
        return best if best is not None else (None,None)

    @lru_cache(None)
    def pair_conflicts(self,M,goal):
        labels=[self.labels[goal][i] for i in idxs(M,self.n)]
        return sum(a!=b for k,a in enumerate(labels) for b in labels[k+1:])

    @lru_cache(None)
    def greedy(self,M,Q,goal):
        if self.homogeneous(M,goal):return (0,None)
        candidates=[]
        for q in idxs(Q,len(NAMES)):
            S=self.successors(M,q)
            gain=self.pair_conflicts(M,goal)-max(self.pair_conflicts(T,goal) for T in S)
            if gain>0:
                candidates.append((-F(gain,COST[q]),COST[q],q))
        if not candidates:return (None,None)
        q=min(candidates)[2]
        tails=[self.greedy(T,Q^(1<<q),goal)[0] for T in self.successors(M,q)]
        return (None,q) if None in tails else (COST[q]+max(tails),q)

    def fixed_bank(self,goal):
        # Pairwise opposing label separation: exact for point targets and
        # independent interval noise with a fixed bank.
        best=None
        for Q in range(ALLQ+1):
            ok=True
            for i in range(self.n):
                for j in range(i+1,self.n):
                    if self.labels[goal][i]==self.labels[goal][j]:continue
                    if not any(abs(self.centers[i][q]-self.centers[j][q])>2*self.eta[q]
                               for q in idxs(Q,len(NAMES))):
                        ok=False;break
                if not ok:break
            if ok:
                c=sum(COST[q] for q in idxs(Q,len(NAMES)))
                cand=(c,Q)
                if best is None or cand<best:best=cand
        return best

    @lru_cache(None)
    def law_first(self,M,Q):
        """Minimax policy required to finish full law before reading s,p."""
        if self.homogeneous(M,"law"):return self.plan(M,Q,"target")[0]
        best=None
        for q in (2,3):
            if not Q&(1<<q):continue
            tails=[self.law_first(T,Q^(1<<q)) for T in self.successors(M,q)]
            if None not in tails:
                c=COST[q]+max(tails)
                if best is None or c<best:best=c
        return best

    def trace(self, actual,goal="target", algorithm="optimal"):
        M,Q=self.full,ALLQ; trail=[]; total=0
        while M and not self.homogeneous(M,goal):
            _,q=(self.plan if algorithm=="optimal" else self.greedy)(M,Q,goal)
            if q is None:break
            total+=COST[q]; trail.append(NAMES[q]);Q^=1<<q
            M=sum(1<<i for i in idxs(M,self.n) if abs(self.centers[i][q]-actual[q])<=self.eta[q])
        if not M or not self.homogeneous(M,goal):return (None,total,pop(M),trail)
        target=next(self.labels[goal][i] for i in idxs(M,self.n))
        return (target,total,pop(M),trail)

    @lru_cache(None)
    def coverage(self,M,Q,budget):
        """Exact maximum covered worlds for disjoint partitions only.
        Every reply is compatible with a unique successor block. Otherwise
        child sums would double-count; reject that unsupported mode.
        """
        if self.homogeneous(M,"target"):return pop(M)
        best=0
        for q in idxs(Q,len(NAMES)):
            if COST[q]>budget:continue
            S=self.successors(M,q)
            assert sum(pop(T) for T in S)==pop(M),"overlapping partition"
            c=sum(self.coverage(T,Q^(1<<q),budget-COST[q]) for T in S)
            best=max(best,c)
        return best

    def costs(self):
        return {goal:{"adaptive":self.plan(self.full,ALLQ,goal)[0],
                      "fixed":(self.fixed_bank(goal) or (None,None))[0],
                      "greedy":self.greedy(self.full,ALLQ,goal)[0]}
                for goal in self.labels}

def main_fixture():
    W=worlds(); m=Fixture(W,F(1,4))
    costs=m.costs()
    assert costs["target"]["adaptive"]==4 and costs["target"]["fixed"]==6
    assert costs["joint"]["adaptive"]==6 and costs["law"]["adaptive"]==4
    lawfirst=m.law_first(m.full,ALLQ);assert lawfirst==6
    trace_info={}
    for alg in ("optimal","greedy"):
        rows=[m.trace(readings(w),algorithm=alg) for w in W]
        assert all(row[0]==w[3] for row,w in zip(rows,W))
        trace_info[alg]={"correct":len(rows),"worst_cost":max(r[1] for r in rows),
                         "terminal_sizes":sorted(set(r[2] for r in rows)),
                         "example_action_words":sorted(set(tuple(r[3]) for r in rows))}
    # Each first query's center response has exactly the same conditional
    # frequencies at x=-1 and x=+1 under uniform admitted worlds. A rule
    # requiring strictly positive immediate target information gain stops.
    independent=0
    for q in range(len(NAMES)):
        minus=sorted(readings(w)[q] for w in W if w[3]==-1)
        plus=sorted(readings(w)[q] for w in W if w[3]==1)
        assert minus==plus;independent+=1
    # Inclusive threshold on selector interval overlap; calibrations and
    # product otherwise perfectly distinguishable by their own centers.
    thresholds={}
    for eta in (F(0),F(1,4),F(49,100),F(1,2),F(3,4),F(1)):
        v=Fixture(W,eta).plan((1<<len(W))-1,ALLQ,"target")[0]
        assert v==(4 if eta<F(1,2) else None)
        thresholds[str(eta)]=v
    # Unknown-source reference/production mismatch: all query readings
    # match an in-model world whose anchored target is negated.
    # Refusing unknown-model answers is impossible from this packet alone.
    mismatched=0;false=0
    for w in W:
        s,p,g0,g1=readings(w)
        ood=(s,-p,g0,g1)
        twin=(w[0],w[1],w[2],-w[3])
        assert readings(twin)==ood
        v,_,_,_=m.trace(ood)
        false+=v==-w[3];mismatched+=1
    assert false==mismatched==16
    # Simpler omitted-law counterexample: assume (g0,g1)=(1,1)
    truncated=Fixture(tuple(w for w in W if w[:2]==(1,1)),F(1,4))
    wrong=sum(truncated.trace(readings(w))[0]==-w[3] for w in W)
    assert wrong==8
    # x=0 target certified immediately by zero product though law unresolved.
    z=Fixture(worlds(zero=True),F(1,4))
    cov=[z.coverage(z.full,ALLQ,B) for B in range(5)]
    assert cov==[0,8,8,8,24]
    return {"worlds":len(W),"costs":costs,"law_first_reference_first":lawfirst,
            "center_replays":trace_info,"all_four_first_center_queries_target_independent":independent,
            "bounded_error_minimax_thresholds":thresholds,
            "omitted_law":{"wrong":wrong,"worlds":len(W)},
            "reference_target_gain_mismatch":{"wrong":false,"worlds":mismatched,"refusals":0},
            "zero_target_model":{"worlds":len(z.W),"guaranteed_world_coverage_budgets_0_to_4":cov}}

def safe_hyperedge_sweep():
    # worlds indexed 0..2; 3 candidate actions, safe sets nonempty;
    # each query has independently admissible subsets of 2 replies.
    FULL=7
    tables=tuple(product((1,2,3),repeat=3))
    obs=[]
    for W in tables:
        replies=tuple(sum(1<<i for i,S in enumerate(W) if S&(1<<r)) for r in range(2))
        killed=sum(1<<H for H in range(1,8) if not any((P&H)==H for P in replies))
        obs.append((replies,killed))
    configs=[]
    for (replies0,k0),(replies1,k1) in product(obs,repeat=2):
        # every bank has all feasible nonempty posteriors, enumerating
        # independent reply combinations directly.
        bank_masks=[(FULL,),tuple(P for P in replies0 if P),
                    tuple(P for P in replies1 if P),
                    tuple(P&Q for P,Q in product(replies0,replies1) if P&Q)]
        kills=(0,k0,k1,k0|k1)
        configs.append((bank_masks,kills))
    checks=0; safe_banks=0; triple_only=0; false_pairwise=0
    for s in product(range(1,8),repeat=3):
        common=[0]*8
        common[0]=7
        for M in range(1,8):
            lo=M&-M
            common[M]=common[M^lo]&s[lo.bit_length()-1]
        minimal=0
        for H in range(1,8):
            if common[H]==0 and all(common[H^(1<<i)]!=0 for i in idxs(H,3)):
                minimal|=1<<H
        if minimal==(1<<7):triple_only+=1
        for posteriors,kills in configs:
            for ps,k in zip(posteriors,kills):
                brute=all(common[P]!=0 for P in ps)
                pred=minimal&~k==0
                assert brute==pred
                safe_banks+=brute;checks+=1
                # Pairwise compatibility alone is not sufficient for common
                # point action. Count the false positive banks explicitly.
                pair_minimal=minimal&sum(1<<H for H in range(1,8) if pop(H)<=2)
                pair_pred=pair_minimal&~k==0
                if pair_pred and not brute:false_pairwise+=1
    assert checks==343*729*4
    # explicit three pair-compatible sets with no shared action globally
    assert (3&6) and (6&5) and (3&5) and (3&6&5)==0
    return {"safe_action_assignments":343,"two_query_tables":729,
            "fixed_banks_per_assignment":4,"exact_bank_comparisons":checks,
            "guaranteed_safe_banks":safe_banks,"triple_only_conflict_assignments":triple_only,
            "wrong_pairwise_only_certifications":false_pairwise}

def run():
    return {"status":"PASS","runtime":"Python 3.12 standard library exact integers/Fraction",
            "scope":"Finite persistent law/context/target worlds, static independently bounded one-use scalar readouts; declared model only, no learned real device",
            "fixture":main_fixture(),"safe_action_hyperedges":safe_hyperedge_sweep(),
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

if __name__=="__main__":
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true");a=p.parse_args()
    s=json.dumps(run(),indent=2,sort_keys=True)+"\n"; out=ROOT/"finite_result.json"
    if a.write:out.write_text(s)
    else:assert out.read_text()==s,"replay mismatch"
    print(s,end="")
