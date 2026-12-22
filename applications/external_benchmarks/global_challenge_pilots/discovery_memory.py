"""RRC/RSC and MR-02/04 application adapter. Python 3.12, stdlib only.

Existing archival splits, exploratory retrospective evaluation. No hardware or
field deployment; standard statistical models are credited as comparators.
"""
from __future__ import annotations
import argparse
import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

S = 1000
FOUNDATION_REVISION = "ecbdc9cb64554911ffc597b42f6a59f1262ace0f"
SOURCES = {
    "weather": ("0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be",
        "https://github.com/vega/vega-datasets/blob/360675726da45d8f416ba57ffff2c0cec05c5e4b/data/seattle-weather.csv",
        "date", "precipitation"),
    "power": ("729b025d984497827cb6b89048d7c2c6a551e7aa727bc47ea0b74a2d1e84675d",
        "https://github.com/jenfly/opsd/blob/e62374961f90a1accced6d2bbca5afe7f9e05045/opsd_germany_daily.csv",
        "Date", "Consumption"),
}
def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()

def rn(a, b):
    return round(Fraction(a, b))

def read_archive(path, kind):
    expected, _, datekey, valkey = SOURCES[kind]
    raw = Path(path).read_bytes()
    need(sha256(raw).hexdigest() == expected, "archive digest mismatch")
    dates, vals = [], []
    for row in csv.DictReader(raw.decode("utf-8").splitlines()):
        d = date.fromisoformat(row[datekey])
        val = Decimal(row[valkey])
        need(val.is_finite() and val >= 0, "invalid reading")
        need(not dates or d == dates[-1] + timedelta(days=1), "calendar gap")
        dates.append(d)
        vals.append(round(Fraction(val) * S))
    return dates, vals

def clip(p, lo=0, hi=S):
    return min(hi, max(lo, p))

def event(x):
    return int(x >= 10*S)

def rain_bin(x):
    return 0 if x == 0 else (1 if x < 10*S else 2)

WEATHER_CUT = ("cut_depth1", "cut_depth2", "cut_depth3")
WEATHER_CONV = ("persistence", "mean3", "mean7", "drift", "ewma20", "ewma50",
                "climatology", "seasonal_climatology", "binary_markov",
                "category_markov1")
POWER_CUT = ("cut_zero", "cut_drift1", "cut_drift3", "cut_drift7", "cut_drift14")
POWER_CONV = ("persistence", "mean3", "mean7", "drift", "ewma20", "ewma50",
              "seasonal_naive", "weekly_mean2", "weekly_mean4", "weekly_mean8",
              "weekly_blend")

def counts_add(table, key, y):
    table[key][0] += y
    table[key][1] += 1

def rate(count, prior, weight=8):
    successes, n = count
    return (Fraction(successes) + weight*prior) / (n+weight)

def weather_model(dates, vals, train_end):
    # All learned tables are frozen strictly before the target split.
    stop = next(i for i,d in enumerate(dates) if d >= train_end)
    ev = [event(x) for x in vals]
    cats = [rain_bin(x) for x in vals]
    global_rate = Fraction(sum(ev[:stop])+1, stop+2)
    buckets = defaultdict(lambda: [0, 0])
    binary, states = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for i in range(3, stop):
        counts_add(buckets, (dates[i].month-1)//3, ev[i])
        counts_add(binary, ev[i-1], ev[i])
        for k in (1,2,3):
            # most recent reading first, ordered preceding cells retained
            counts_add(states, tuple(cats[i-j] for j in range(1,k+1)), ev[i])
    return global_rate, buckets, binary, states

def weather_preds(dates, vals, train_end):
    glob,buckets,binary,states = weather_model(dates, vals, train_end)
    ev, cats = [event(x) for x in vals], [rain_bin(x) for x in vals]
    levels = {}
    out = {}
    for i in range(1,len(vals)):
        current = ev[i-1]*S
        for a in (20,50):
            levels[a] = current if a not in levels else rn((100-a)*levels[a]+a*current,100)
        if i < 3:
            continue
        prev = ev[i-2]*S
        preds = dict(persistence=current, drift=clip(2*current-prev),
                     mean3=rn(sum(ev[max(0,i-3):i])*S,min(i,3)),
                     mean7=rn(sum(ev[max(0,i-7):i])*S,min(i,7)),
                     ewma20=levels[20], ewma50=levels[50],
                     climatology=round(glob*S),
                     seasonal_climatology=round(rate(buckets[(dates[i].month-1)//3],glob)*S),
                     binary_markov=round(rate(binary[ev[i-1]],glob)*S))
        p = glob
        for k in (1,2,3):
            key = tuple(cats[i-j] for j in range(1,k+1))
            p = rate(states[key], p)
            preds[f"cut_depth{k}"] = round(p*S)
        preds["category_markov1"] = preds["cut_depth1"]
        # A conventional ordered-state Markov/backoff estimator with the same
        # features, tables and shrinkage. Algebraically identical, not a rival
        # with privileged information.
        for k in (1,2,3):
            p2 = glob
            history = tuple(reversed(cats[i-k:i]))
            for j in range(1,k+1):
                successes,n = states[history[:j]]
                p2 = (successes + 8*p2)/(n+8)
            preds[f"matched_depth{k}"] = round(p2*S)
            need(preds[f"matched_depth{k}"] == preds[f"cut_depth{k}"], "matched Markov")
        out[i] = preds
    return out

def power_preds(vals):
    out, levels = {}, {}
    for i in range(1,len(vals)):
        current = vals[i-1]
        for a in (20,50):
            levels[a] = current if a not in levels else rn((100-a)*levels[a]+a*current,100)
        if i < 56:
            continue
        anchor = vals[i-7]
        preds = dict(persistence=current, mean3=rn(sum(vals[i-3:i]),3),
                     mean7=rn(sum(vals[i-7:i]),7), drift=max(0,2*current-vals[i-2]),
                     ewma20=levels[20], ewma50=levels[50],
                     seasonal_naive=anchor, weekly_blend=rn(current+anchor,2),
                     cut_zero=anchor, matched_zero=anchor)
        for n in (2,4,8):
            preds[f"weekly_mean{n}"] = rn(sum(vals[i-7*j] for j in range(1,n+1)),n)
        for n in (1,3,7,14):
            recent = vals[i-n:i]
            prior = vals[i-n-7:i-7]
            preds[f"cut_drift{n}"] = max(0,anchor+rn(sum(a-b for a,b in zip(recent,prior)),n))
            preds[f"matched_drift{n}"] = max(0,anchor+rn(sum(recent)-sum(prior),n))
            need(preds[f"cut_drift{n}"] == preds[f"matched_drift{n}"], "matched seasonal")
        out[i] = preds
    return out

def scored(dates, truth, rows, start, end, metric):
    idx = [i for i,d in enumerate(dates) if start <= d < end]
    need(idx and all(i in rows for i in idx), "missing forecast in planned cohort")
    names = list(rows[idx[0]])
    loss = dict.fromkeys(names,0)
    rec = []
    for i in idx:
        for k in names:
            e = abs(truth[i]-rows[i][k])
            loss[k] += e*e if metric=="Brier" else e
        rec.append([str(dates[i-1]),str(dates[i]),truth[i],rows[i]])
    return {"planned":len(idx),"paired":len(idx),"numerators":loss,
            "denominator":len(idx)*(S*S if metric=="Brier" else S),
            "record_sha256":digest(rec)}

def evaluate(kind, dates, vals):
    if kind=="weather":
        dev, test, end = (date(2014,1,1),date(2015,1,1),date(2016,1,1))
        truth = [S*event(x) for x in vals]
        dp = weather_preds(dates,vals,dev)
        hp = weather_preds(dates,vals,test)
        cand,conv,metric = WEATHER_CUT,WEATHER_CONV,"Brier"
    else:
        dev,test,end = (date(2013,1,1),date(2015,1,1),date(2018,1,1))
        truth=vals
        dp=hp=power_preds(vals)
        cand,conv,metric=POWER_CUT,POWER_CONV,"MAE"
    d = scored(dates,truth,dp,dev,test,metric)
    h = scored(dates,truth,hp,test,end,metric)
    selected = min(cand,key=lambda k:d["numerators"][k])
    conventional = min(conv,key=lambda k:d["numerators"][k])
    match = selected.replace("cut_","matched_")
    need(h["numerators"][selected]==h["numerators"][match], "matched control mismatch")
    return dict(metric=metric,source_sha256=SOURCES[kind][0],source_url=SOURCES[kind][1],
                development_start=str(dev),holdout_start=str(test),end_exclusive=str(end),
                development=d,holdout=h,selected_candidate=selected,
                selected_conventional=conventional,matched_conventional=match,
                scope="retrospective reused archived holdout; not a fresh prospective evaluation")

# Exact Bloch vector carrier. E=(0,0,1), orthogonal visible Z projection.
H=((0,0,1),(0,-1,0),(1,0,0))
PHASE=((0,-1,0),(1,0,0),(0,0,1))
E=(0,0,1)
AXES=((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1),(0,0,0))
def dot(r,x):
    return sum(a*b for a,b in zip(r,x))
def apply(a,x):
    return tuple(dot(row,x) for row in a)
def right(row,a):
    return tuple(dot(row,col) for col in zip(*a))
def rank(rows):
    r=[list(map(Fraction,x)) for x in rows]
    j=0
    for col in range(3):
        p=next((i for i in range(j,len(r)) if r[i][col]),None)
        if p is None: continue
        r[j],r[p]=r[p],r[j]
        u=r[j][col]
        r[j]=[v/u for v in r[j]]
        for i in range(len(r)):
            if i!=j:
                u=r[i][col]
                r[i]=[v-u*w for v,w in zip(r[i],r[j])]
        j+=1
    return j
def closure(actions):
    basis=[E]; rounds=0
    while True:
        prior=len(basis)
        for r,a in product(tuple(basis),actions):
            v=right(r,a)
            if rank(basis+[v])>len(basis):basis.append(v)
        if len(basis)==prior:break
        rounds+=1
    return basis,rounds

def quantum_certificate():
    result={}
    for label,actions in (("H_only",(H,)),("H_S",(H,PHASE))):
        basis,rounds=closure(actions)
        checks=0
        # For these signed-permutation matrices, each recognition basis is a
        # signed coordinate row. Derive each reduced update independently.
        def reduced(a,z):
            out=[]
            for r in basis:
                target=right(r,a)
                found=[(i,s) for i,b in enumerate(basis) for s in (-1,1)
                       if tuple(s*x for x in b)==target]
                need(len(found)==1,"invariant basis")
                i,s=found[0];out.append(s*z[i])
            return tuple(out)
        for n in range(5):
            for word in product(actions,repeat=n):
                for x in AXES:
                    full=x
                    z=tuple(dot(r,x) for r in basis)
                    for a in word:full=apply(a,full);z=reduced(a,z)
                    need(z==tuple(dot(r,full) for r in basis),"future closure")
                    checks+=1
        result[label]=dict(rank=len(basis),minimum_extra_channels=len(basis)-1,
                           growth_rounds=rounds,basis=basis,exact_word_state_controls=checks,
                           matched_conventional="full Bloch rotation; identical Z predictions")
    # Same initial visible population, distinct phase. H recombines X into Z.
    plus,minus=AXES[:2]
    need(dot(E,plus)==dot(E,minus)==0,"equal initial population")
    need(dot(E,apply(H,plus))==1 and dot(E,apply(H,minus))==-1,"phase control")
    # RSC: on Z, H's recognized corner is zero but H*H is identity.
    z=AXES[4]
    once=apply(H,z)
    visible_once=dot(E,once)
    two=dot(E,apply(H,once))
    seam=dot(E,apply(H,(once[0],once[1],0)))
    need(two==visible_once**2+seam==1,"composition seam")
    return dict(result=result,phase_blind_witness={"initial_Z":[0,0],"after_H_Z":[1,-1]},
                composition={"recognized_product":0,"seam":seam,"actual_HH_Z":two},
                scope="ideal finite Bloch carrier; incompatible channels require separate copies; no hardware shots")

def build(data):
    return dict(schema="discovered-foundations-application-v1",
                foundation_revision=FOUNDATION_REVISION,
                foundation_paths=["theorum/24_clock_free_recognition_seam_cut_calculus.md",
                                  "theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md",
                                  "theorum/morphic_recognition/04_future_complete_linear_recognition.md"],
                power_linear_cut={"endpoint_row":[1,0,0],"target_row":[1,1,-1],
                   "complementary_row":[0,1,-1],
                   "endpoint_rank":rank([(1,0,0)]),
                   "joint_rank":rank([(1,0,0),(1,1,-1)]),
                   "minimum_extra_channels":rank([(1,0,0),(1,1,-1)])-rank([(1,0,0)])},
                runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                applications={k:evaluate(k,*read_archive(Path(data)/(k+".csv"),k)) for k in SOURCES},
                quantum=quantum_certificate())

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("bench","verify"))
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--certificate",type=Path,required=True)
    a=p.parse_args()
    packet=build(a.data)
    if a.mode=="bench":
        with a.certificate.open("x") as f:json.dump(packet,f,sort_keys=True,indent=2);f.write("\n")
    else:need(json.loads(a.certificate.read_text())==json.loads(json.dumps(packet)),"certificate mismatch")
    print(json.dumps(packet,sort_keys=True,indent=2))
if __name__=="__main__":main()
