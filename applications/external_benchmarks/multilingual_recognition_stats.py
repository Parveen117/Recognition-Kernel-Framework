"""Separate statistical relation-cue probe on raw XNLI strings.
No precomputed parses. Train only on dev; report held-out test at fixed threshold.
This is a heuristic classifier, not a four-state proof/verification result.
"""
import argparse,csv,hashlib,io,json,re,zipfile
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from multilingual_recognition import SHA256,LANGS,NEG,tokenise,raw_clause,BLOCK_EN,BLOCK_HI

LABELS={"entailment":0,"neutral":1,"contradiction":2}
def features(p,h,lang):
    a,b=tokenise(p,lang),tokenise(h,lang)
    A,B=set(a),set(b); n=max(len(a),1); m=max(len(b),1)
    overlap=len(A&B); ja=overlap/max(len(A|B),1)
    base=[len(a),len(b),len(b)/n,overlap/max(len(A),1),overlap/max(len(B),1),ja,
          len(A-B),len(B-A),float(B<=A)]
    neg_a=bool(A&NEG[lang]);neg_b=bool(B&NEG[lang])
    ordered=SequenceMatcher(a=a,b=b,autojunk=False)
    matches=sum(x.size for x in ordered.get_matching_blocks())
    # Surface cues for role, scope, polarity and positional structure.
    a2=set(zip(a,a[1:]));b2=set(zip(b,b[1:]))
    x,y=raw_clause(p,lang),raw_clause(h,lang)
    na={word for word in A if word.isnumeric()};nb={word for word in B if word.isnumeric()}
    block=BLOCK_EN if lang=="en" else BLOCK_HI
    cues=[matches/n,matches/m,ordered.ratio(),len(a2&b2)/max(len(b2),1),
       len(set(a[:3])&set(b[:3]))/max(len(set(b[:3])),1),
       len(set(a[-3:])&set(b[-3:]))/max(len(set(b[-3:])),1),
       float(neg_a),float(neg_b),float(neg_a!=neg_b),
       float(bool(na)),float(bool(nb)),float(bool(na and nb and na!=nb)),
       len(A&block),len(B&block),float(bool(x)),float(bool(y)),
       float(bool(x and y and x[0]==y[0]))]
    return base,base+cues

def read(z,split,lang):
    out=[]
    with z.open("XNLI-1.0/xnli."+split+".tsv") as f:
        for r in csv.DictReader(io.TextIOWrapper(f,encoding="utf-8"),delimiter="\t"):
            if r["language"]!=lang:continue
            b,c=features(r["sentence1"],r["sentence2"],lang)
            out.append((b,c,LABELS[r["gold_label"]],r["promptID"],r["pairID"]))
    return out

def metrics(pred,y,ids):
    if not len(ids): return {"n":0,"correct":0}
    return {"n":int(len(ids)),"correct":int((pred[ids]==y[ids]).sum()),
            "false_entailments":int(((pred[ids]==0)&(y[ids]!=0)).sum()),
            "false_contradictions":int(((pred[ids]==2)&(y[ids]!=2)).sum())}

def evaluate(path):
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if sha!=SHA256:raise ValueError("dataset checksum")
    results={}
    with zipfile.ZipFile(path) as z:
        for lang in LANGS:
            dev=read(z,"dev",lang);test=read(z,"test",lang)
            ytrain=np.array([row[2] for row in dev]);y=np.array([row[2] for row in test])
            result={"train_dev":len(dev),"test_total":len(test),"method":{}}
            predictions={};confs={}
            for i,name in enumerate(("lexical","relational_cues")):
                a=np.asarray([r[i] for r in dev]);b=np.asarray([r[i] for r in test])
                model=make_pipeline(StandardScaler(),LogisticRegression(C=1.0,max_iter=1000,random_state=0))
                model.fit(a,ytrain)
                prob=model.predict_proba(b); p=prob.argmax(axis=1); c=prob.max(axis=1)
                predictions[name]=p;confs[name]=c
                result["method"][name]={"all":metrics(p,y,np.arange(len(y))),
                    "confidence_0.8":metrics(p,y,np.flatnonzero(c>=.8))}
            # Same observed test population, chosen by the relational probe's
            # confidence, *not* the actual labels. No threshold tuning.
            ids=np.flatnonzero(confs["relational_cues"]>=.8)
            result["same_relational_0.8_subset"]={k:metrics(v,y,ids) for k,v in predictions.items()}
            results[lang]=result
    return {"archive_sha256":sha,"dataset":"XNLI 1.0 English/Hindi","models":"two standardized logistic regressions per language, fixed C=1; train on dev; report all test and fixed 0.8 confidence; no selection by test labels","results":results}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");a=p.parse_args();print(json.dumps(evaluate(a.archive),indent=2,sort_keys=True))
