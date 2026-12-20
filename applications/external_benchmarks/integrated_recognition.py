"""Question-task-evidence-answer recognition: supervised, scoped RAGTruth probe."""
import argparse, hashlib, json, re, sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from ai_ragtruth import confusion, sha, read

TOKEN=re.compile(r"[a-z]+(?:'[a-z]+)?|\d+(?:[.,]\d+)*",re.I)
NUM=re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?!\w)")
SENT=re.compile(r"(?<=[.!?])\s+|\n+")
NEG={"not","no","never","none","cannot","without","false","neither"}
STOP=set("a an the in on by for from with of at to and or is are was were be been being that this it as has have had they their he she you your i we our about which what who where when how do does did can could will would should may might".split())
TASKS=("QA","Data2txt","Summary")
DATA_PIN="c103204b9ce28d6bbad859304bf30de72b8ed8fe"
SOURCE_HASH="0dffc26ea9f3c1c3d7c7e8336b56ef1646e3cec876edffcca3c9c624d12d578b"
RESPONSE_HASH="e4c2e4ac24fff676d8984cc61c35d791612fadc58015335d97dd632375e18073"
def tokens(s):
    return TOKEN.findall(s.lower())
def content(s):
    return frozenset(t for t in tokens(s) if t not in STOP)
def nums(s):
    return frozenset(x.replace(",","") for x in NUM.findall(s))
def fraction(a,b):
    return len(a&b)/max(1,len(a))
def split(s):
    return [v.strip() for v in SENT.split(s) if v.strip()] or [""]
def flatten(value,path=()):
    """Keep typed path and value together; null is an obligation, not a fact."""
    if isinstance(value,dict):
        for k,v in value.items():yield from flatten(v,path+(k,))
    elif isinstance(value,list):
        for i,v in enumerate(value):yield from flatten(v,path+("item",))
    else:
        key=" ".join(path)
        yield key,value
def prepare(source):
    task=source["task_type"]; raw=source["source_info"]
    if task=="QA":
        q=raw["question"]; text=re.sub(r"(?im)^passage\s+\d+\s*:\s*","",raw["passages"]); units=split(text); prompt=q+" "+source["prompt"].split("Bear in mind")[0]
        null_keys=()
    elif task=="Data2txt":
        q=source["prompt"].split("Structured data:",1)[0]; prompt=q
        if "Structured data:" not in source["prompt"]:raise ValueError("missing instruction delimiter")
        flat=list(flatten(raw)); text="\n".join(k+": "+str(v) for k,v in flat if v is not None)
        units=[k+": "+v2 for k,v in flat if v is not None for v2 in split(str(v))]
        null_keys=tuple(content(k) for k,v in flat if v is None)
    elif task=="Summary":
        q=source["prompt"].split("\n",1)[0]; prompt=q; text=raw; units=split(raw); null_keys=()
    else:raise ValueError("unknown task")
    return task,q,prompt,text,tuple((content(u),nums(u),bool(content(u)&NEG)) for u in units),null_keys

def summarize(values):
    return [float(np.mean(values)),float(np.min(values)),float(np.max(values))]

def features(prepared,answer):
    task,q,prompt,text,units,null_keys=prepared
    a=content(answer); e=content(text); qt=content(q); pt=content(prompt)
    n=nums(answer); en=nums(text); an=tokens(answer)
    claims=split(answer)
    # Conventional global text statistics. Both learned feature models receive task type.
    common=[float(task==k) for k in TASKS]+[len(an),len(a),len(claims),len(n),len(set(an))/max(1,len(an)),
            len(a&NEG),float(not a),len(e),fraction(a,e),fraction(e,a),fraction(n,en),
            len(a-e),len(n-en),len(a&e)/max(1,len(a|e))]
    # A claim must survive the locally related evidence cut, not simply match the union.
    local=[]; numeric=[]; contradiction=[]; coherence=[]; anchored=[]; qlocal=[]; null_mentions=[]
    for claim in claims:
        ct=content(claim); cn=nums(claim); cneg=bool(ct&NEG)
        scores=[fraction(ct,et) for et,_,_ in units]
        top=max(range(len(units)),key=lambda i:(scores[i],len(ct&units[i][0]),-i))
        u,un,neg=units[top]
        # number/polarity checked within selected evidence, and independently
        # record best co-location among evidence units sharing nonnumeric anchors.
        anchors=frozenset(t for t in ct if not t[0].isdigit() and t not in NEG)
        matches=[fraction(cn,nn)*fraction(anchors,tt) for tt,nn,_ in units]
        local.append(scores[top]); numeric.append(fraction(cn,un) if cn else 1.)
        contradiction.append(float(cneg!=neg)*scores[top])
        coherence.append(max(matches) if cn else scores[top])
        anchored.append(fraction(ct,e)-scores[top])
        qlocal.append(fraction(qt,u)*scores[top])
        null_mentions.append(max((fraction(k,ct) for k in null_keys if k),default=0.))
    relation=sum((summarize(v) for v in (local,numeric,contradiction,coherence,anchored,null_mentions)),[])
    # Task/question remains a complementary channel, never inserted into evidence.
    # Prompt constraints contribute a separate readout rather than being treated as facts.
    bounds=re.search(r"(\d+)\s*-\s*(\d+)\s*words",prompt,re.I)
    cap=re.search(r"within\s+(\d+)\s+words",prompt,re.I)
    deviation=(max(0,int(bounds[1])-len(an),len(an)-int(bounds[2])) if bounds else
               max(0,len(an)-int(cap[1])) if cap else 0)
    intent=[fraction(qt,a),fraction(a,qt),fraction(qt,e),fraction(pt,a),fraction(a,pt),
            fraction(a-qt,e),fraction(a-e,qt),len(qt),deviation,float(bool(qt&NEG)),*summarize(qlocal)]
    return common,relation,intent

def threshold(y,p,target):
    if target=="balanced":
        order=np.argsort(-p,kind="stable"); pp=p[order]; yy=y[order]
        ends=np.r_[np.flatnonzero(pp[:-1]!=pp[1:]),len(pp)-1]
        tp=np.cumsum(yy)[ends]; fp=(ends+1)-tp
        scores=(tp/y.sum()+1-fp/(len(y)-y.sum()))/2
        return float(pp[ends[np.argmax(scores)]])
    # Highest threshold achieving requested empirical calibration recall.
    positive=np.sort(p[y==1])
    return float(positive[int(np.floor((1-target)*len(positive)))])
def model():
    return HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,learning_rate=0.08,l2_regularization=1.0,random_state=42)
def is_cal(sid):
    return int(hashlib.sha256(("rkf-v2:"+sid).encode()).hexdigest(),16)%5==0
def report(y,p,tasks,thresholds):
    result={}
    for task in ("ALL",*TASKS):
        mask=np.ones(len(y),dtype=bool) if task=="ALL" else tasks==task
        if not mask.any():continue
        yy=y[mask];pp=p[mask]
        result[task]={"n":int(mask.sum()),"auc":float(roc_auc_score(yy,pp)),"average_precision":float(average_precision_score(yy,pp)),
                      **{k:confusion(zip(pp>=t,yy)) for k,t in thresholds.items()}}
    return result

def run(sources,responses):
    if sha(sources)!=SOURCE_HASH or sha(responses)!=RESPONSE_HASH:raise ValueError("source pin mismatch")
    ss={}
    for s in read(sources):
        if s["source_id"] in ss:raise ValueError("duplicate source")
        ss[s["source_id"]]=prepare(s)
    rows=[];seen=set(); excluded=Counter()
    for r in read(responses):
        rid=r["id"];sid=r["source_id"];sp=r["split"]; task=ss[sid][0]
        if rid in seen:raise ValueError("duplicate response")
        seen.add(rid)
        if r["quality"]!="good":excluded["non_good_quality"]+=1;continue
        if sp=="test" and task=="Summary":excluded["previously_examined_summary_test"]+=1;continue
        part=("cal" if is_cal(sid) else "fit") if sp=="train" else "test"
        a=r["response"]; label=any(not l.get("implicit_true",False) for l in r["labels"])
        c,rel,question=features(ss[sid],a)
        rows.append((rid,sid,task,part,label,a,c,rel,question))
    sids={k:{r[1] for r in rows if r[3]==k} for k in ("fit","cal","test")}
    if any(sids[a]&sids[b] for a,b in (("fit","cal"),("fit","test"),("cal","test"))):raise ValueError("source leakage")
    splitname=np.array([r[3] for r in rows]); fit=splitname=="fit";cal=splitname=="cal";test=splitname=="test"
    y=np.array([r[4] for r in rows],dtype=int); tasks=np.array([r[2] for r in rows])
    C=np.array([r[6] for r in rows]); R=np.array([r[7] for r in rows]); Q=np.array([r[8] for r in rows])
    results={}; prediction_digests={}
    candidates={"global_evidence":C,"local_relations":np.column_stack([C,R]),"integrated":np.column_stack([C,R,Q])}
    def record(name,pc,pt):
        # Calibration only; never search threshold on untouched task test.
        th={"balanced":threshold(y[cal],pc,"balanced"),"recall95":threshold(y[cal],pc,.95)}
        results[name]={"thresholds":th,"calibration":report(y[cal],pc,tasks[cal],th),"test":report(y[test],pt,tasks[test],th)}
        prediction_digests[name]=hashlib.sha256(json.dumps([(r[0],float(v)) for r,v in zip(np.array(rows,dtype=object)[test],pt)],separators=(",",":")).encode()).hexdigest()
    for name,X in candidates.items():
        m=model().fit(X[fit],y[fit]);record(name,m.predict_proba(X[cal])[:,1],m.predict_proba(X[test])[:,1])
    A=np.array([r[5] for r in rows])
    m=make_pipeline(TfidfVectorizer(ngram_range=(1,2),min_df=3,max_features=40000),LogisticRegression(max_iter=300,random_state=42))
    m.fit(A[fit],y[fit]);record("answer_only_tfidf",m.predict_proba(A[cal])[:,1],m.predict_proba(A[test])[:,1])
    return {"source_commit":DATA_PIN,"source_sha256":sha(sources),"response_sha256":sha(responses),"script_sha256":sha(__file__),
            "python":sys.version.split()[0],"split":{"responses":dict(Counter(splitname)),"source_counts":{k:len(v) for k,v in sids.items()},
            "excluded":dict(excluded)},"models":results,"predictions_sha256":prediction_digests,
            "scope":"Exploratory supervised response-level lexical/relational probe; no semantic entailment or self-learning claim; Summary test frozen and not reused."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("sources",type=Path);p.add_argument("responses",type=Path)
    a=p.parse_args()
    if sys.version_info[:2]!=(3,12):raise RuntimeError("Python 3.12 required")
    print(json.dumps(run(a.sources,a.responses),indent=2,sort_keys=True))
