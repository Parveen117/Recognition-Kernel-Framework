"""WG-03: real-data, label-oracle-directed support repair and frozen evaluation."""
import argparse
import hashlib
import json
import sys
from importlib.resources import files
from pathlib import Path
import numpy as np
import sklearn
from sklearn.datasets import load_iris, load_wine, load_digits
from sklearn.tree import DecisionTreeClassifier

SOURCE = "bd1790684c8bebc09e935cd34e61aaa94a8f9aee"
SEEDS = (22031, 22032, 22033)
PINS = {
    "iris": ("iris.csv", "f13ffa8fdd56fd8e6c8d16d4081a3fbd3114bcd0aae4256c43205169cd9d1449", load_iris, 5, 12, 4),
    "wine": ("wine_data.csv", "10e8a802908b34f86e5da8ce962f3c806694bc98450a18f61851af59f324bede", load_wine, 5, 20, 8),
    "digits": ("digits.csv.gz", "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22", load_digits, 8, 60, 12),
}
METHODS = ("initial", "coverage_repair", "random", "farthest", "uncertainty")
POLICIES = ("guided", "gini", "full_support", "cart", "knn")
TRAIN_RADIUS = 1
RADII = (0, 1, 2, 3)

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def split(y, seed, initial_per_class):
    rng=np.random.default_rng(seed)
    initial,pool,cal,test=[],[],[],[]
    for k in np.unique(y):
        ids=rng.permutation(np.flatnonzero(y==k))
        nt,nc=len(ids)//4,len(ids)//5
        test.extend(ids[:nt]);cal.extend(ids[nt:nt+nc])
        initial.extend(ids[nt+nc:nt+nc+initial_per_class])
        pool.extend(ids[nt+nc+initial_per_class:])
    return tuple(rng.permutation(ids).astype(int) for ids in (initial,pool,cal,test))

def fit_bins(x,y,ids,max_features):
    # Thresholds and relevance from the small initial labeled set only.
    bounds=np.quantile(x[ids],[1/3,2/3],axis=0,method="linear")
    z=np.sum(x[:,None,:]>bounds[None,:,:],axis=1).astype(np.int8)
    t=y[ids]
    opposing=t[:,None]!=t[None,:]
    scores=[]
    for j in range(z.shape[1]):
        col=z[ids,j]
        score=int(np.count_nonzero(opposing & (col[:,None]!=col[None,:])))
        if len(np.unique(col))>1:scores.append((-score,j))
    chosen=[j for _,j in sorted(scores)[:max_features]]
    if not chosen:raise ValueError("All initial observations constant")
    return z[:,chosen],chosen,bounds[:,chosen].tolist()

def distances(a,b):
    return np.count_nonzero(a[:,None,:]!=b[None,:,:],axis=2).astype(np.int16)

def select_cover(near,uncovered,available):
    gains=near[:,uncovered].sum(axis=1,dtype=np.int64)
    return max(available,key=lambda i:(int(gains[i]),-i)),gains

def acquire(z,y_initial,initial,pool,budget,method,oracle,seed):
    """Only oracle(selected_id) exposes additional training labels."""
    if method=="initial":budget=0
    centers=z[initial].copy();labels=np.asarray(y_initial).copy()
    pp=z[pool]
    dp=distances(pp,pp)
    neigh=dp<=TRAIN_RADIUS
    mins=distances(pp,centers).min(axis=1)
    available=list(range(len(pool)))
    rng=np.random.default_rng(seed+918)
    selected=[];chosen_labels=[];trace=[]
    before=int(np.count_nonzero(mins<=TRAIN_RADIUS))
    for step in range(budget):
        uncovered=mins>TRAIN_RADIUS
        if method=="coverage_repair" and uncovered.any():
            i,gains=select_cover(neigh,uncovered,available)
            score=int(gains[i])
            rule="max_marginal_support_coverage"
        elif method=="random":
            i=int(rng.choice(available));score=None;rule="random"
        elif method=="farthest":
            i=max(available,key=lambda j:(int(mins[j]),-j));score=int(mins[i]);rule="farthest"
        else:
            # Standard five-neighbour uncertainty, also the repair fallback.
            d=distances(pp[available],centers)
            nn=np.argsort(d,axis=1,kind="stable")[:,:min(5,len(labels))]
            votes=np.stack([(labels[nn]==k).sum(axis=1) for k in np.unique(labels)],axis=1)
            top=np.sort(votes,axis=1)
            a=min(range(len(available)),key=lambda j:(int(top[j,-1]),
                 int(top[j,-1]-top[j,-2]) if top.shape[1]>1 else int(top[j,-1]),j))
            i=available[a];score=int(top[a,-1]);rule="knn_uncertainty"
        iid=int(pool[i])
        label=int(oracle(iid))
        old=int(np.count_nonzero(mins<=TRAIN_RADIUS))
        mins=np.minimum(mins,dp[i])
        new=int(np.count_nonzero(mins<=TRAIN_RADIUS))
        if rule=="max_marginal_support_coverage":
            assert new-old==score
        centers=np.concatenate((centers,z[[iid]]),axis=0)
        labels=np.concatenate((labels,[label]))
        selected.append(iid);chosen_labels.append(label);available.remove(i)
        trace.append([iid,label,old,new,rule,score])
    return np.array(list(initial)+selected,dtype=int),labels,dict(
        pool_size=len(pool),supported_before=before,
        supported_after=int(np.count_nonzero(mins<=TRAIN_RADIUS)),
        selected=selected,trace=trace)

def full_support(x,centers,labels,r):
    mask=np.count_nonzero(centers!=x,axis=1)<=r
    labs=np.unique(labels[mask])
    return int(labs[0]) if len(labs)==1 else -1

def counts(pred,y):
    p=np.asarray(pred);y=np.asarray(y)
    return dict(total=len(y),correct=int(np.count_nonzero(p==y)),
                wrong=int(np.count_nonzero((p!=-1)&(p!=y))),
                abstain=int(np.count_nonzero(p==-1)))

def calibrate(z,labels,cz,cy):
    rows=[]
    # Symmetric, full-readout calibration; no ordering policy enters radius choice.
    for r in RADII:
        p=[full_support(x,z,labels,r) for x in cz]
        s=counts(p,cy);rows.append(dict(radius=r,**s,utility=s["correct"]-2*s["wrong"]))
    best=max(rows,key=lambda a:(a["utility"],a["correct"],-a["wrong"],-a["radius"]))
    return best["radius"],rows

def pair_count(counts):
    n=int(sum(counts));return (n*n-sum(int(v)*int(v) for v in counts))//2

def next_probe(centers,labels,remaining_budget,remaining,policy,classes):
    best=None
    for p in remaining:
        branches=[]
        for v in range(3):
            keep=remaining_budget>=(centers[:,p]!=v)
            ct=np.bincount(labels[keep],minlength=classes)
            branches.append(ct)
        residues=[pair_count(ct) for ct in branches]
        if policy=="guided":
            key=(max(residues),sum(residues),p)
        else:
            # Conventional membership-weighted Gini; overlapping support
            # branches are memberships, not a calibrated probability model.
            # Sum of n*Gini = 2 * pairs / n, divided by total memberships.
            n=sum(int(ct.sum()) for ct in branches)
            imp=sum(2.0*pc/int(ct.sum()) for pc,ct in zip(residues,branches) if ct.sum())
            key=(imp/n if n else 0.0,p)
        if best is None or key<best[0]:best=(key,p)
    return best[1]

def infer(x,centers,labels,r,policy):
    # x is accessed only at the selected feature; no target access.
    d=len(x);remaining=list(range(d));trace=[]
    budgets=np.full(len(labels),r,dtype=int)
    classes=int(labels.max())+1
    min_queries=(d+1)//2
    while True:
        if not len(labels):return -1,trace,"unsupported"
        labs=np.unique(labels)
        if len(trace)>=min_queries and len(labs)==1:return int(labs[0]),trace,"admitted"
        if not remaining:return -1,trace,"ambiguous"
        p=next_probe(centers,labels,budgets,remaining,policy,classes)
        v=int(x[p]);trace.append([p,v]);remaining.remove(p)
        budgets=budgets-(centers[:,p]!=v)
        keep=budgets>=0;centers=centers[keep];labels=labels[keep];budgets=budgets[keep]

def evaluate(z,center_ids,labels,r,test,y,seed):
    centers=z[center_ids]
    cart=DecisionTreeClassifier(random_state=seed).fit(centers,labels)
    out={p:[] for p in POLICIES}; reasons={p:{} for p in POLICIES}
    for iid in test:
        x=z[iid]
        for p in ("guided","gini"):
            v,tr,status=infer(x,centers,labels,r,p)
            out[p].append([int(iid),v,len(tr),tr])
            reasons[p][status]=reasons[p].get(status,0)+1
        v=full_support(x,centers,labels,r)
        out["full_support"].append([int(iid),v,len(x),[]])
        v=int(cart.predict(x.reshape(1,-1))[0])
        nodes=cart.decision_path(x.reshape(1,-1)).indices
        used=sorted({int(cart.tree_.feature[n]) for n in nodes if cart.tree_.feature[n]>=0})
        out["cart"].append([int(iid),v,len(used),used])
        ds=np.count_nonzero(centers!=x,axis=1)
        nn=np.argsort(ds,kind="stable")[:min(5,len(labels))]
        v=int(np.argmax(np.bincount(labels[nn],minlength=int(labels.max())+1)))
        out["knn"].append([int(iid),v,len(x),[]])
    result={}
    for p,rows in out.items():
        result[p]=dict(**counts([x[1] for x in rows],y[test]),
                       queries=sum(x[2] for x in rows),max_queries=max(x[2] for x in rows),
                       reasons=reasons[p],prediction_trace_sha256=digest(rows))
    return result

def one_dataset(name):
    filename,expected,loader,ninitial,budget,max_features=PINS[name]
    source=files("sklearn.datasets.data").joinpath(filename).read_bytes()
    if hashlib.sha256(source).hexdigest()!=expected:raise ValueError(f"Source bytes mismatch: {name}")
    data=loader();x=np.asarray(data.data);y=np.asarray(data.target,dtype=int)
    folds=[]
    for seed in SEEDS:
        initial,pool,cal,test=split(y,seed,ninitial)
        assert set(initial)|set(pool)|set(cal)|set(test)==set(range(len(y)))
        assert sum(map(len,(initial,pool,cal,test)))==len(y)
        z,features,bounds=fit_bins(x,y,initial,max_features)
        row=dict(seed=seed,initial=initial.tolist(),pool=pool.tolist(),
                 calibration=cal.tolist(),test=test.tolist(),features=features,bounds=bounds,
                 methods={})
        for method in METHODS:
            used=set()
            allowed=set(pool.tolist())
            def oracle(i):
                if i not in allowed or i in used:raise AssertionError("Illegal label access")
                used.add(i);return y[i]
            train,labels,repair=acquire(z,y[initial],initial,pool,budget,method,oracle,seed)
            assert len(used)==(0 if method=="initial" else budget)
            assert set(train)==set(initial)|used
            radius,calibration=calibrate(z[train],labels,z[cal],y[cal])
            row["methods"][method]=dict(label_count=len(train),radius=radius,
                calibration=calibration,repair=repair,
                evaluation=evaluate(z,train,labels,radius,test,y,seed))
        folds.append(row)
    agg={}
    for method in METHODS:
        agg[method]=dict(
            labels=sum(r["methods"][method]["label_count"] for r in folds),
            pool=sum(r["methods"][method]["repair"]["pool_size"] for r in folds),
            support_before=sum(r["methods"][method]["repair"]["supported_before"] for r in folds),
            support_after=sum(r["methods"][method]["repair"]["supported_after"] for r in folds),
            evaluation={p:{k:sum(r["methods"][method]["evaluation"][p][k] for r in folds)
                           for k in ("total","correct","wrong","abstain","queries")}
                        for p in POLICIES})
    return dict(rows=len(y),raw_features=x.shape[1],sha256=expected,folds=folds,aggregate=agg)

def build():
    if sys.version_info[:2]!=(3,12) or sklearn.__version__!="1.8.0" or np.__version__!="2.3.5":
        raise RuntimeError("Replay requires Python 3.12, scikit-learn 1.8.0, NumPy 2.3.5")
    return dict(schema="discovery-learning/v1",source_commit=SOURCE,seeds=SEEDS,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        numpy=np.__version__,sklearn=sklearn.__version__,
        datasets={name:one_dataset(name) for name in PINS})

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",type=Path);g.add_argument("--verify",type=Path)
    a=p.parse_args();c=build()
    serial=json.dumps(c,sort_keys=True,separators=(",",":"))+"\n"
    if a.write:a.write.write_text(serial,encoding="utf-8")
    elif a.verify.read_text(encoding="utf-8")!=serial:raise SystemExit("FAIL: certificate differs")
    for name,ds in c["datasets"].items():
        print(name)
        for m,r in ds["aggregate"].items():
            print(m,r["support_after"],"/",r["pool"],r["evaluation"]["guided"],
                  "gini",r["evaluation"]["gini"],"full",r["evaluation"]["full_support"],
                  "cart",r["evaluation"]["cart"],"knn",r["evaluation"]["knn"])
    print("PASS: exact frozen replay")
if __name__=="__main__":
    main()
