"""Class-holdout model-adequacy experiment: sklearn's UCI optical digits.
Class-conditioned support sets are established conformal machinery;
the integration refuses a point claim when model support is absent/ambiguous.
No OOD calibration or threshold tuning.
"""
from fractions import Fraction
from pathlib import Path
import argparse, hashlib, json
import numpy as np
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split

ALPHA=Fraction(1,10)
SEED=20261220
HELD=((0,1),(2,3),(4,5),(6,7),(8,9))
K=3
SOURCE_SHA256="cb36c1e6760294f1398c6cccb1c255888f369dab86ab4f9b5e70dafae09b4779"

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def upper_rank(values,alpha=ALPHA):
    """Split conformal finite-sample rank; None means +infinity."""
    ordered=sorted(values); n=len(ordered)
    rank=((n+1)*(alpha.denominator-alpha.numerator)+alpha.denominator-1)//alpha.denominator
    return rank, None if rank>n else ordered[rank-1]

def accepted(score,threshold):
    return threshold is None or score<=threshold

def class_dist(query,train,labels,known):
    # Integer squared L2, kth nearest in each class; no standardization fitted to test.
    diff=query.astype(np.int32)[:,None,:]-train.astype(np.int32)[None,:,:]
    d=np.sum(diff*diff,axis=2)
    # Same metric for traditional global distance and per-class support.
    per=np.column_stack([np.partition(d[:,labels==c],K-1,axis=1)[:,K-1] for c in known])
    glob=np.partition(d,K-1,axis=1)[:,K-1]
    nearest=labels[d.argmin(axis=1)]
    return per,glob,nearest

def candidate_sets(scores,known,thresholds):
    return [[int(c) for s,c,t in zip(row,known,thresholds) if accepted(int(s),t)] for row in scores]

def eval_metrics(preds,y,unknown):
    ood=np.isin(y,unknown);sets=preds
    single=np.array([len(s)==1 for s in sets])
    nonempty=np.array([bool(s) for s in sets])
    correct=np.array([len(s)==1 and s[0]==int(g) for s,g in zip(sets,y)])
    in_set=np.array([int(g) in s for s,g in zip(sets,y)])
    return dict(id_n=int((~ood).sum()),ood_n=int(ood.sum()),
        id_single=int((single&~ood).sum()),id_single_correct=int((correct&~ood).sum()),
        id_label_in_set=int((in_set&~ood).sum()),id_empty=int((~nonempty&~ood).sum()),
        id_ambiguous=int((nonempty&~single&~ood).sum()),
        ood_single=int((single&ood).sum()),ood_nonempty=int((nonempty&ood).sum()))

def data():
    X,y=load_digits(return_X_y=True)
    X=np.asarray(X,dtype="<i2");y=np.asarray(y,dtype="<i2")
    source=hashlib.sha256(X.tobytes(order="C")+y.tobytes(order="C")).hexdigest()
    if source!=SOURCE_SHA256:raise ValueError("unexpected digits dataset content")
    return X,y,source

def run():
    X,y,source=data()
    folds=[];totals={}
    for i,unknown in enumerate(HELD):
        known=sorted(set(range(10))-set(unknown))
        inidx=np.flatnonzero(np.isin(y,known))
        oodidx=np.flatnonzero(np.isin(y,unknown))
        # Test labels used only to predefine held classes and stratify static splits.
        fit,rem=train_test_split(inidx,test_size=.4,stratify=y[inidx],random_state=SEED+i)
        cal,testid=train_test_split(rem,test_size=.5,stratify=y[rem],random_state=SEED+100+i)
        test=np.r_[testid,oodidx]
        assert not(set(fit)&set(cal) or set(fit)&set(test) or set(cal)&set(test))
        pc,gc,nc=class_dist(X[cal],X[fit],y[fit],known)
        pt,gt,nt=class_dist(X[test],X[fit],y[fit],known)
        ranks=[];thresholds=[]
        for j,c in enumerate(known):
            r,t=upper_rank([int(v) for v in pc[y[cal]==c,j]])
            ranks.append(dict(label=c,n=int((y[cal]==c).sum()),rank=r,threshold=t))
            thresholds.append(t)
        # Standard distance baseline, conventional nearest label plus calibrated support.
        gr,gq=upper_rank([int(v) for v in gc])
        global_sets=[[int(c)] if accepted(int(g),gq) else [] for c,g in zip(nt,gt)]
        # Conventional confidence rejection, multinomial logistic trained only on known fit.
        m=LogisticRegression(C=1,max_iter=2000,solver="lbfgs")
        m.fit(X[fit]/16.,y[fit]);probc=m.predict_proba(X[cal]/16.);probt=m.predict_proba(X[test]/16.)
        # Quantize to integer for deterministic finite-score rank.
        mc=np.rint((1-probc.max(axis=1))*1_000_000).astype(np.int64)
        mt=np.rint((1-probt.max(axis=1))*1_000_000).astype(np.int64)
        mr,mq=upper_rank([int(v) for v in mc])
        ml=[int(v) for v in m.classes_[probt.argmax(axis=1)]]
        confidence_sets=[[c] if accepted(int(v),mq) else [] for c,v in zip(ml,mt)]
        # Same conventional point classifier without any guard.
        methods={"logistic_forced":[[c] for c in ml],"logistic_calibrated_confidence":confidence_sets,
                 "global_knn_calibrated_distance":global_sets,
                 "class_conditioned_support_adequacy":candidate_sets(pt,known,thresholds)}
        metrics={name:eval_metrics(s,y[test],unknown) for name,s in methods.items()}
        for name,z in metrics.items():
            dest=totals.setdefault(name,{k:0 for k in z})
            for k,v in z.items():dest[k]+=v
        folds.append(dict(held_out=list(unknown),fit_n=len(fit),cal_n=len(cal),id_test_n=len(testid),ood_test_n=len(oodidx),
            split_sha256=digest([fit.tolist(),cal.tolist(),test.tolist()]),
            class_calibration=ranks,global_knn_calibration=dict(n=len(cal),rank=gr,threshold=gq),
            confidence_calibration=dict(n=len(cal),rank=mr,threshold=mq),
            counts=metrics,decision_sha256=digest(methods)))
    payload=dict(dataset="sklearn.load_digits (UCI optical handwritten digits copy)",dataset_sha256=source,
        features=64,rows=len(X),held_out=[list(p) for p in HELD],train_cal_id_test_proportions=[.6,.2,.2],
        seed=SEED,k=K,alpha=str(ALPHA),sklearn=__import__("sklearn").__version__,numpy=np.__version__,
        folds=folds,aggregate=totals)
    return dict(payload,certificate_sha256=digest(payload))

def main():
    p=argparse.ArgumentParser();p.add_argument("--verify");a=p.parse_args()
    r=run()
    if a.verify:
        ok=r==json.loads(Path(a.verify).read_text())
        print("PASS" if ok else "FAIL");raise SystemExit(0 if ok else 1)
    print(json.dumps(r,indent=2,sort_keys=True))
if __name__=="__main__":main()
