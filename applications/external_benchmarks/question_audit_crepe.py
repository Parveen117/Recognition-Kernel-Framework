"""Retrospective raw-question + retrieved-evidence pilot on CREPE.

A statistical review-priority estimator, not a factual proof or semantic parser.
No annotation (comments, corrections, gold presupposition) used as input.
"""
import json, re, argparse, hashlib, collections
from pathlib import Path
import numpy as np
from scipy.sparse import hstack, csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, precision_score, recall_score, f1_score, accuracy_score, balanced_accuracy_score

TOKEN=re.compile(r"[a-z]+(?:'[a-z]+)?|\d+", re.I)
NEG={"not","no","never","cannot","neither","none","without","n't","isn't","aren't","doesn't","don't","didn't","can't","won't","wasn't","weren't"}
MODAL={"may","might","could","would","possible","perhaps","sometimes","alleged","seems","apparently"}
STOP=set(ENGLISH_STOP_WORDS)|NEG|MODAL|{"eli","explain","why","how","what","when","where","who","which","please"}
CUES=[r"^why\b",r"^how\b",r"^what\b",r"^when\b",r"^where\b",r"^who\b",r"\b(always|never|all|every|none|only)\b",r"\b(more|less|better|worse|than)\b",r"\b(cause|causes|caused|because|effect|reason)\b",r"\b(not|never|cannot|no)\b",r"\b(if|unless|assuming|suppose)\b",r"\b(is|are|was|were)\b",r"\b(can|could|would|should|must)\b",r"\b(still|again|stop|started|continue)\b",r"\b(ever|any|some)\b"]
def words(t):return TOKEN.findall(t.lower())
def qterms(t):return [w for w in words(t) if w not in STOP and len(w)>1]
def qfeatures(t):
    tok=words(t)
    return [len(tok),len(set(tok)),t.count("?"),sum(c.isdigit() for c in t)]+[int(re.search(c,t.lower()) is not None) for c in CUES]
def features(question, passages):
    # Candidate anchors (not disambiguated semantic roles). Contrastive cues are
    # co-occurrence proxies only, never factual support/refutation.
    qs=qterms(question); s=set(qs); qneg=bool(set(words(question))&NEG)
    if not s: return [0.]*16+[1.]
    scores=[]; same=[]; opposite=[]; modal=[]; pairs=[]; reverse=[]; phrase=[]
    source_best=[]
    for p in passages:
        best=0.
        for sent in re.split(r"[.!?;\n]+",p):
            w=words(sent); ws=set(w); score=len(s&ws)/len(s)
            if not score:continue
            best=max(best,score);scores.append(score)
            if bool(ws&NEG)==qneg:same.append(score)
            else:opposite.append(score)
            if ws&MODAL:modal.append(score)
            if len(qs)>=2:
                a,b=qs[0],qs[-1]
                if a!=b and a in ws and b in ws:
                    (pairs if w.index(a)<w.index(b) else reverse).append(score)
            ww=" ".join(w)
            if any(" ".join(qs[i:i+2]) in ww for i in range(len(qs)-1)):phrase.append(score)
        source_best.append(best)
    mx=lambda x:max(x,default=0.)
    # Threshold defined before test, for reporting lexical four-corner candidates.
    support=mx(same)>=.65;contrast=mx(opposite)>=.65
    states=[int(support and not contrast),int(contrast and not support),int(support and contrast),int(not support and not contrast)]
    return [mx(scores),mx(same),mx(opposite),mx(modal),mx(pairs),mx(reverse),mx(phrase),
            float(np.mean(source_best)) if source_best else 0.,sum(x>=.65 for x in source_best),sum(x>=.5 for x in source_best),
            sum(x>=.65 for x in same),sum(x>=.65 for x in opposite),mx(same)-mx(opposite)]+states
def load(path):
    rows=[]; skipped=0
    with open(path) as f:
        for line in f:
            r=json.loads(line);labs={x.replace("_"," ").lower() for x in r["labels"]}
            if labs not in ({"normal"},{"false presupposition"}):skipped+=1;continue
            rows.append((r["id"],r["question"],r["passages"],int("false presupposition" in labs)))
    if len({r[0] for r in rows}) != len(rows):raise ValueError("duplicate ids")
    return rows, skipped
def metrics(y,p,t):
    z=p>=t
    tp=int(np.sum(z&(y==1)));fp=int(np.sum(z&(y==0)));tn=int(np.sum(~z&(y==0)));fn=int(np.sum(~z&(y==1)))
    return dict(threshold=float(t),tp=tp,fp=fp,tn=tn,fn=fn,
                accuracy=float(accuracy_score(y,z)),balanced_accuracy=float(balanced_accuracy_score(y,z)),
                precision=float(precision_score(y,z,zero_division=0)),recall=float(recall_score(y,z,zero_division=0)),
                f1=float(f1_score(y,z,zero_division=0)),false_positive_rate=fp/(fp+tn))
def eval_model(train,dev,test,y,yd,yt,weights):
    clf=LogisticRegression(C=1.,max_iter=1500,class_weight=weights,random_state=0)
    clf.fit(train,y)
    d=clf.predict_proba(dev)[:,1];p=clf.predict_proba(test)[:,1]
    candidates=np.linspace(.05,.95,181)
    choices=[metrics(yd,d,t) for t in candidates]
    pick=max(choices,key=lambda m:(m["f1"],m["precision"],m["threshold"]))
    # High-recall review mode: dev recall >= .9, maximize specificity.
    high=max([m for m in choices if m["recall"]>=.90],key=lambda m:(1-m["false_positive_rate"],m["precision"],m["threshold"]),default=None)
    out=dict(test_average_precision=float(average_precision_score(yt,p)),test_roc_auc=float(roc_auc_score(yt,p)),
             dev_f1_operating_point=pick,test_f1_operating_point=metrics(yt,p,pick["threshold"]))
    if high:out.update(dev_high_recall_operating_point=high,test_high_recall_operating_point=metrics(yt,p,high["threshold"]))
    return out,p
def run(paths):
    sets=[]; provenance={}
    for name,path in zip(["train","dev","test"],paths):
        rows,skip=load(path);sets.append(rows)
        provenance[name]=dict(sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),rows=len(rows),skipped_disagreements=skip,positive=sum(r[3] for r in rows))
    ids=[set(r[0] for r in rr) for rr in sets]
    if any(ids[i]&ids[j] for i in range(3) for j in range(i)):raise ValueError("overlapping split ids")
    questions=[[r[1] for r in rr] for rr in sets]
    labels=[np.array([r[3] for r in rr]) for rr in sets]
    vec=TfidfVectorizer(ngram_range=(1,2),min_df=2,max_features=30000,sublinear_tf=True)
    tf=[vec.fit_transform(questions[0]),*(vec.transform(q) for q in questions[1:])]
    qraw=[np.array([qfeatures(q) for q in qq],dtype=float) for qq in questions]
    qs=StandardScaler().fit(qraw[0]);q=[hstack([t,csr_matrix(qs.transform(z))],format="csr") for t,z in zip(tf,qraw)]
    eraw=[np.array([features(r[1],r[2]) for r in rr]) for rr in sets]
    es=StandardScaler().fit(eraw[0]);e=[hstack([x,csr_matrix(es.transform(z))],format="csr") for x,z in zip(q,eraw)]
    b,bp=eval_model(*q,*labels,"balanced");i,ip=eval_model(*e,*labels,"balanced")
    corner=np.asarray(eraw[2][:,-4:]);names=["same_polarity_only","contrast_cue_only","both_candidate_cues","neither_candidate_cue"]
    states={name:dict(rows=int(corner[:,k].sum()),false_premise_labels=int((corner[:,k]*labels[2]).sum())) for k,name in enumerate(names)}
    trace=hashlib.sha256()
    for row,a,c in zip(sets[2],bp,ip):trace.update(json.dumps([row[0],row[3],round(float(a),10),round(float(c),10)],separators=(",",":")).encode()+b"\n")
    return dict(dataset="CREPE (tasksource/CREPE mirror)",provenance=provenance,majority_normal_test_accuracy=float(1-labels[2].mean()),
                question_only=b,question_plus_retrieval=i,lexical_candidate_states=states,prediction_trace_sha256=trace.hexdigest())
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("train");ap.add_argument("dev");ap.add_argument("test");a=ap.parse_args()
    print(json.dumps(run([a.train,a.dev,a.test]),indent=2,sort_keys=True))
