"""Finite-sample split-conformal admission adapter (standard statistical method).

Score producer is fixed on training data before calibration. Calibration proof
certifies rank selection, not exchangeability, distribution validity or
individual truth. A model-derived singleton is a statistical candidate,
never an exact world fact or an actuator authorization.
"""
from fractions import Fraction
import argparse
from pathlib import Path
import hashlib
import json
from recognition_completion import digest

def fit_rank(scores,alpha):
    a=Fraction(alpha)
    if not 0<a<1 or not scores:raise ValueError("alpha and nonempty calibration")
    vals=sorted(Fraction(s) for s in scores)
    k=((len(vals)+1)*(1-a)).__ceil__()
    q=None if k>len(vals) else str(vals[k-1])
    body={"alpha":str(a),"n":len(vals),"rank":k,"score_threshold":q,
          "sorted_scores":[str(v) for v in vals]}
    return dict(body,sha256=digest(body))

def verify_rank(calibration):
    try:return calibration==fit_rank(calibration["sorted_scores"],calibration["alpha"])
    except (ValueError,TypeError,KeyError,ZeroDivisionError):return False

def admit_scores(calibration,scores):
    if not verify_rank(calibration):raise ValueError("rank replay failed")
    if not scores or any(not isinstance(k,str) or not k for k in scores):raise ValueError("label set")
    q=calibration["score_threshold"]
    selected=sorted(k for k,s in scores.items() if q is None or Fraction(s)<=Fraction(q))
    return {"candidate_labels":selected,"status":"statistical_singleton" if len(selected)==1 else "statistical_ambiguity" if selected else "statistical_empty",
            "commitment_scope":"EXCHANGEABILITY_CONDITIONAL_MARGINAL_COVERAGE_ONLY"}

def wine(path):
    import numpy as np
    from sklearn.model_selection import train_test_split
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    raw=Path(path).read_bytes()
    source_sha=hashlib.sha256(raw).hexdigest()
    if source_sha!="6be6b1203f3d51df0b553a70e57b8a723cd405683958204f96d23d7cd6aea659":raise ValueError("source hash")
    data=np.loadtxt(path,delimiter=",")
    X=data[:,1:];y=data[:,0].astype(int);ids=np.arange(len(y))
    rest,te=train_test_split(ids,test_size=.2,stratify=y,random_state=20261220)
    tr,ca=train_test_split(rest,test_size=.25,stratify=y[rest],random_state=20261221)
    # All cut thresholds fit on training only; same 13 ternary feature inputs for each method.
    cuts=np.quantile(X[tr],[1/3,2/3],axis=0)
    Z=(X>cuts[0]).astype(int)+(X>cuts[1]).astype(int)
    labels=sorted(set(map(int,y[tr])))
    def relational(row):
        d={j:int(np.min(np.count_nonzero(Z[tr][y[tr]==j]!=row,axis=1))) for j in labels}
        m=min(d.values());return {str(j):str(v-m) for j,v in d.items()}
    lr=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,random_state=0))
    lr.fit(Z[tr],y[tr])
    def conventional(row):
        p=lr.predict_proba(row.reshape(1,-1))[0]
        # quantize nonconformity consistently before calibration and test
        return {str(int(j)):str(Fraction(round(float(1-v)*1000000),1000000)) for j,v in zip(lr.classes_,p)}
    results={}
    for name,fn in [("relational_nearest_signature_margin",relational),("conventional_logistic",conventional)]:
        cal=fit_rank([fn(Z[i])[str(y[i])] for i in ca],"1/10")
        records=[]
        for i in te:
            s=fn(Z[i]);a=admit_scores(cal,s)
            records.append(dict(id=int(i),gold=str(y[i]),scores=s,**a))
        results[name]={"calibration":cal,"heldout_n":len(records),
          "label_set_covered":sum(r["gold"] in r["candidate_labels"] for r in records),
          "singleton":sum(len(r["candidate_labels"])==1 for r in records),
          "singleton_correct":sum(r["candidate_labels"]==[r["gold"]] for r in records),
          "empty":sum(not r["candidate_labels"] for r in records),
          "total_set_size":sum(len(r["candidate_labels"]) for r in records),"records":records,"trace_sha256":digest(records)}
    return {"dataset_sha256":source_sha,"split":{"train":list(map(int,tr)),"calibration":list(map(int,ca)),"test":list(map(int,te))},
            "alpha":"1/10","features":13,"results":results}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("wine_data");p.add_argument("--verify");a=p.parse_args();r=wine(a.wine_data)
    if a.verify:
        ok=json.loads(Path(a.verify).read_text())==r
        print("PASS" if ok else "FAIL");raise SystemExit(0 if ok else 1)
    print(json.dumps(r,indent=2,sort_keys=True))
