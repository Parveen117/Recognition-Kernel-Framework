"""RD-01 exact bounded anchor certificate; Python 3.12 standard library only."""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
import heapq
import json
from pathlib import Path
import random
import sys

SCHEMA = "rd01-anchor-v1"
ZERO = F(0)
ONE = F(1)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def shift(a, b, channel, r, p):
    if channel == "A":
        return (a+r)%p,b
    if channel == "B":
        return a,(b+r)%p
    raise ValueError("undeclared channel")


def lift(state, action, p):
    # The typed source, ordered history and endpoint are retained on the
    # operator-word carrier. The zero specialization removes the word alone.
    source, history, endpoint = state
    channel,r = action
    return source,history+(action,),shift(*endpoint,channel,r,p)


def project(state):
    return state[2]


def tv(x,y):
    return sum(abs(a-b) for a,b in zip(x,y))/2


def rotate(prob,r):
    p=len(prob)
    return tuple(prob[(k-r)%p] for k in range(p))


def validate(n,edges,anchors):
    if n<1: raise ValueError("empty graph")
    for u,v,c in edges:
        if not 0<=u<n or not 0<=v<n or not ZERO<=c<=ONE:
            raise ValueError("invalid edge or budget")
    for u,c in anchors.items():
        if not 0<=u<n or not ZERO<=c<=ONE:
            raise ValueError("invalid anchor or budget")


def bounds(n, edges, anchors):
    """Multi-source shortest paths, clipped at 1."""
    validate(n,edges,anchors)
    adj=[[] for _ in range(n)]
    for u,v,c in edges:
        adj[u].append((v,c));adj[v].append((u,c))
    d=[ONE]*n
    heap=[]
    for u,c in anchors.items():
        if c<d[u]:
            d[u]=c;heapq.heappush(heap,(c,u))
    while heap:
        dist,u=heapq.heappop(heap)
        if dist!=d[u]: continue
        for v,c in adj[u]:
            if dist+c<d[v]:
                d[v]=dist+c;heapq.heappush(heap,(d[v],v))
    return tuple(d)


def independent_bounds(n,edges,anchors):
    """Independent Floyd-Warshall computation on a graph with virtual root."""
    validate(n,edges,anchors)
    root=n
    # Values >=1 can be safely truncated because all edges are nonnegative.
    d=[[ONE]*(n+1) for _ in range(n+1)]
    for i in range(n+1): d[i][i]=ZERO
    for u,v,c in edges:
        d[u][v]=d[v][u]=min(d[u][v],c)
    for u,c in anchors.items():
        d[root][u]=d[u][root]=c
    for k in range(n+1):
        for i in range(n+1):
            for j in range(n+1):
                d[i][j]=min(d[i][j],d[i][k]+d[k][j])
    return tuple(d[root][:n])


def extremizer(bound, targets, p):
    if p<2: raise ValueError("at least two labels needed")
    # In the de-rotated frame every prediction places b mass on a fixed
    # erroneous offset. This simultaneously attains all worst-case bounds.
    return [rotate((ONE-b,b)+(ZERO,)*(p-2),t) for b,t in zip(bound,targets)]


def verify_witness(edges,anchors,targets,p,b,witness):
    if len(witness)!=len(b): return False
    for i,prob in enumerate(witness):
        if len(prob)!=p or any(x<0 for x in prob) or sum(prob)!=1:
            return False
        if ONE-prob[targets[i]]!=b[i]:
            return False
    for u,c in anchors.items():
        if ONE-witness[u][targets[u]]>c: return False
    for u,v,c in edges:
        if tv(rotate(witness[u],targets[v]-targets[u]),witness[v])>c: return False
    return True


def cases():
    yield "connected_sharp",5,[(0,1,F(1,8)),(1,2,F(1,4)),(2,3,F(1,8)),(3,4,F(1,2))],{0:F(1,8)},[0,1,3,4,2]
    yield "disconnected",5,[(0,1,ZERO),(2,3,ZERO)],{0:ZERO},[1,2,0,4,3]
    yield "multiple_anchors",4,[(0,1,F(1,4)),(1,2,F(1,4)),(2,3,F(1,4))],{0:ZERO,3:F(1,8)},[1,0,4,3]
    yield "no_anchors",3,[(0,1,ZERO),(1,2,ZERO)],{},[1,2,3]
    rng=random.Random(39161220)
    for idx in range(100):
        n=rng.randint(2,9)
        edges=[(u,v,F(rng.randint(0,8),8)) for u in range(n) for v in range(u+1,n) if rng.randrange(3)==0]
        anchors={u:F(rng.randint(0,8),8) for u in range(n) if rng.randrange(4)==0}
        targets=[rng.randrange(5) for _ in range(n)]
        yield f"seeded_{idx}",n,edges,anchors,targets


def run():
    p=5
    word_tests=0
    # Each action is typed and its own zero-specialization square commutes.
    for a in range(p):
        for b in range(p):
            initial=((a,b),(),(a,b))
            for ch in ("A","B"):
                for r in range(p):
                    first=(ch,r)
                    s=lift(initial,first,p)
                    assert project(s)==shift(a,b,ch,r,p)
                    for ch2 in ("A","B"):
                        for r2 in range(p):
                            second=(ch2,r2)
                            new=lift(s,second,p)
                            assert new[0]==(a,b) and new[1]==(first,second)
                            assert project(new)==shift(*project(s),ch2,r2,p)
                            word_tests+=1
    # Same endpoint, different retained ordered words.
    q=((0,0),(),(0,0))
    ab=lift(lift(q,("A",1),p),("B",2),p)
    ba=lift(lift(q,("B",2),p),("A",1),p)
    assert project(ab)==project(ba) and ab!=ba
    rows=[]
    for name,n,edges,anchors,targets in cases():
        b=bounds(n,edges,anchors)
        assert b==independent_bounds(n,edges,anchors)
        witness=extremizer(b,targets,p)
        assert verify_witness(edges,anchors,targets,p,b,witness)
        # Every bound below 1/2 gives a unique correct maximum. Above 1/2
        # the simultaneously saturating witness is confidently wrong.
        for i,value in enumerate(b):
            y=targets[i]; prob=witness[i]
            if value<F(1,2): assert prob[y]>max(prob[k] for k in range(p) if k!=y)
            elif value>F(1,2): assert prob[y]<max(prob[k] for k in range(p) if k!=y)
            else: assert prob[y]==max(prob[k] for k in range(p) if k!=y)
        rows.append({"case":name,"n":n,"edges":len(edges),"anchors":len(anchors),
                     "bound":[str(x) for x in b],"unique_recognition":sum(x<F(1,2) for x in b),
                     "witness_sha256":digest([[str(x) for x in q] for q in witness])})
    # Independent rejection of an incorrectly tightened value and a wrong offset.
    _,n,e,a,t=next(cases())
    b=bounds(n,e,a); w=extremizer(b,t,p); wrong=list(b);wrong[1]=ZERO
    assert not verify_witness(e,a,t,p,wrong,w)
    # Equivariance + separation with an unanchored, systematically wrong offset.
    d0=(ZERO,ONE)+(ZERO,)*(p-2)
    for shift_r in range(1,p):
        assert tv(rotate(d0,shift_r),d0)==ONE
    result={"schema":SCHEMA,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "operator_words_checked":word_tests,"graph_cases":len(rows),"cases":rows,
            "negative_controls":["history_collision_retained","wrong_bound_rejected","unanchored_wrong_offset"]}
    return {"payload":result,"sha256":digest(result)}


def main():
    if sys.version_info[:2]!=(3,12): raise SystemExit("Python 3.12 required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    parser.add_argument("--verify",type=Path)
    args=parser.parse_args()
    result=run()
    if args.verify:
        if json.loads(args.verify.read_text())!=result:
            raise SystemExit("FAIL: exact anchor replay differs")
    if args.output:
        with args.output.open("x") as f: json.dump(result,f,indent=2);f.write("\n")
    print("PASS:",result["payload"]["operator_words_checked"],"typed two-action words;",result["payload"]["graph_cases"],"exact graph witnesses;",result["sha256"])


if __name__=="__main__":
    main()
