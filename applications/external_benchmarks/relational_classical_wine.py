"""Train-only exact observation completion on UCI Wine chemical-analysis data."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from recognition_completion import solve, verify, digest

PIN = "6be6b1203f3d51df0b553a70e57b8a723cd405683958204f96d23d7cd6aea659"
FEATURES = ("alcohol", "malic_acid", "ash", "alcalinity_of_ash", "magnesium",
    "total_phenols", "flavanoids", "nonflavanoid_phenols", "proanthocyanins",
    "color_intensity", "hue", "od280_od315", "proline")
COSTS = dict.fromkeys(FEATURES, 1)

def train_bins(x):
    return np.quantile(x, [1/3,2/3], axis=0, method="linear")
def transform(x, boundaries):
    return np.sum(x[:,None,:] > boundaries[None,:,:],axis=1).astype(int)
def worlds_from(x,y,indices):
    return [{"id":str(i),"target":str(y[i]),"readings":dict(zip(FEATURES,map(str,x[i])))} for i in indices]

def ent(worlds):
    from collections import Counter
    k=Counter(w["target"] for w in worlds)
    p=np.array(list(k.values()))/len(worlds)
    return -float(sum(p*np.log2(p)))

def greedy(worlds, remaining):
    """Standard categorical ID3, using the same finite training populations."""
    labels={w["target"] for w in worlds}
    if len(labels)==1: return {"target":next(iter(labels))}
    choices=[]
    for p in remaining:
        groups={}
        for w in worlds: groups.setdefault(w["readings"][p],[]).append(w)
        if len(groups)<2: continue
        conditional=sum(len(g)/len(worlds)*ent(g) for g in groups.values())
        choices.append((conditional,p,groups))
    if not choices: return {"abstain":True}
    _,p,groups=min(choices,key=lambda item:(item[0],item[1]))
    return {"probe":p,"branches":{v:greedy(g,[q for q in remaining if q!=p]) for v,g in sorted(groups.items())}}

def predict_tree(tree, read):
    """Policy only accesses requested observations through read(), never the target."""
    path=[]
    while tree is not None:
        if "target" in tree:return tree["target"],path
        if "abstain" in tree:return None,path
        p=tree["probe"]
        if any(old==p for old,v in path):raise ValueError("repeated probe")
        v=read(p)
        path.append([p,v])
        tree=tree["branches"].get(v)
    return None,path

def predict_static(worlds,probes,read):
    path=[[p,read(p)] for p in probes]
    targets={w["target"] for w in worlds if all(w["readings"][p]==v for p,v in path)}
    return (next(iter(targets)) if len(targets)==1 else None),path

def depth(tree):
    if "probe" not in tree:return 0
    return 1+max(depth(t) for t in tree["branches"].values())

def score(rows):
    n=len(rows);chosen=[r for r in rows if r["prediction"] is not None]
    correct=sum(r["target"]==r["prediction"] for r in chosen)
    return dict(total=n,admitted=len(chosen),correct=correct,wrong=len(chosen)-correct,
                coverage=len(chosen)/n,selective_accuracy=correct/len(chosen) if chosen else None,
                correct_fraction=correct/n,query_count=sum(r["queries"] for r in rows),
                mean_queries=sum(r["queries"] for r in rows)/n,
                max_queries=max(r["queries"] for r in rows),
                mean_queries_admitted=sum(r["queries"] for r in chosen)/len(chosen) if chosen else None)

def run(path):
    data=Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=PIN:raise ValueError("unexpected source bytes")
    parsed=np.loadtxt(path,delimiter=",")
    if parsed.shape!=(178,14):raise ValueError("unexpected shape")
    y=parsed[:,0].astype(int).astype(str);x=parsed[:,1:]
    predictions={}
    def add(name,i,pred,nq,path):
        # Evaluation only: target is never provided to the acquisition policy.
        predictions.setdefault(name, []).append(dict(id=int(i),target=y[i],prediction=pred,queries=nq,path=path))
    folds=[]
    for fold,(train,test) in enumerate(StratifiedKFold(n_splits=5,shuffle=True,random_state=734).split(x,y)):
        thresholds=train_bins(x[train])
        binned=transform(x,thresholds)
        worlds=worlds_from(binned,y,train)
        cert=solve(worlds,COSTS,{})
        if not verify(worlds,COSTS,{},cert):raise RuntimeError("finite certificate failed")
        if cert["minimum_adaptive"] is None:raise RuntimeError("model has unresolvable collision; cannot report exact separator")
        plan=cert["minimum_adaptive"]["tree"]
        fixed=cert["minimum_static"]["probes"]
        id3=greedy(worlds,list(FEATURES))
        cart=DecisionTreeClassifier(random_state=734).fit(binned[train],y[train])
        svm_bin=make_pipeline(StandardScaler(),SVC(C=1.0,kernel="rbf",gamma="scale")).fit(binned[train],y[train])
        svm_raw=make_pipeline(StandardScaler(),SVC(C=1.0,kernel="rbf",gamma="scale")).fit(x[train],y[train])
        for i in test:
            read=lambda p:str(binned[i,FEATURES.index(p)])
            for name,tree in [("relational_adaptive",plan),("conventional_greedy_id3",id3)]:
                pred,trace=predict_tree(tree,read)
                add(name,i,pred,len(trace),trace)
            pred,trace=predict_static(worlds,fixed,read)
            add("relational_static",i,pred,len(trace),trace)
            pred,trace=predict_static(worlds,FEATURES,read)
            add("exact_signature_full",i,pred,len(trace),trace)
            cart_nodes=cart.decision_path(binned[i:i+1]).indices
            path_features=sorted({int(cart.tree_.feature[n]) for n in cart_nodes if cart.tree_.feature[n]>=0})
            add("conventional_cart_binned",i,str(cart.predict(binned[i:i+1])[0]),len(path_features),path_features)
            add("conventional_svm_binned",i,str(svm_bin.predict(binned[i:i+1])[0]),13,list(range(13)))
            add("conventional_svm_raw",i,str(svm_raw.predict(x[i:i+1])[0]),13,list(range(13)))
        folds.append(dict(fold=fold,train_rows=train.tolist(),test_rows=test.tolist(),thresholds=thresholds.tolist(),
                          training_certificate=cert,training_greedy_max_depth=depth(id3),
                          training_cart_max_depth=cart.get_depth()))
    for rows in predictions.values():
        if len(rows)!=178 or len({r["id"] for r in rows})!=178:raise RuntimeError("split accounting")
    import sklearn
    import sys
    return dict(dataset_url="https://archive.ics.uci.edu/ml/machine-learning-databases/wine/wine.data",
        dataset_sha256=PIN,features=list(FEATURES),declared_probe_costs=COSTS,
        protocol="5-fold stratified seed 734; bins from train-only 1/3 and 2/3 quantiles; held-out evaluations",
        python=sys.version.split()[0],numpy=np.__version__,scikit_learn=sklearn.__version__,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        completion_sha256=hashlib.sha256(Path(__file__).with_name("recognition_completion.py").read_bytes()).hexdigest(),
        folds=folds,results={k:score(v) for k,v in predictions.items()},
        heldout_trace_sha256={k:digest(sorted(v,key=lambda r:r["id"])) for k,v in predictions.items()})

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("data");a=p.parse_args()
    print(json.dumps(run(a.data),indent=2,sort_keys=True))
