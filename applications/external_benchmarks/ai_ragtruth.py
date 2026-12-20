"""External held-out RAGTruth summary response review benchmark (not truth certification)."""
import argparse, hashlib, json, sys
from collections import Counter
from pathlib import Path
import ai_hallucination_recognition_engine as rnke

SOURCE_COMMIT="c103204b9ce28d6bbad859304bf30de72b8ed8fe"
ENGINE_COMMIT="454f3b19725b61f17d1ad8489a6491939f5f673f"
PROMPT="Summarize the supplied source."
def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(path):
    with open(path,encoding="utf-8") as f:
        for line in f: yield json.loads(line)
def confusion(pairs):
    c=Counter(tp=0,tn=0,fp=0,fn=0)
    for pred,y in pairs:c["tp" if pred and y else "fp" if pred else "fn" if y else "tn"]+=1
    tp,tn,fp,fn=(c[k] for k in ("tp","tn","fp","fn"))
    def div(a,b): return a/b if b else None
    return dict(c, precision=div(tp,tp+fp),recall=div(tp,tp+fn),specificity=div(tn,tn+fp),
                balanced_accuracy=(div(tp,tp+fn)+div(tn,tn+fp))/2 if tp+fn and tn+fp else None,
                accuracy=div(tp+tn,tp+tn+fp+fn),review_rate=div(tp+fp,tp+tn+fp+fn),
                missed_hallucination_rate_among_cleared=div(fn,fn+tn))
def run(sources_path,responses_path):
    sources={}
    for s in read(sources_path):
        if s["source_id"] in sources:raise ValueError("duplicate source")
        sources[s["source_id"]]=s
    groups={"train":[],"test":[]}; excluded=Counter(); ids=set()
    for r in read(responses_path):
        if r["id"] in ids:raise ValueError("duplicate response")
        ids.add(r["id"])
        s=sources[r["source_id"]]
        if s["task_type"]!="Summary":excluded["non_summary"]+=1;continue
        if r["quality"]!="good":excluded["non_good_quality"]+=1;continue
        ref=s["source_info"]; answer=r["response"]
        if not isinstance(ref,str) or not isinstance(answer,str):raise ValueError("non-string summary")
        # The updated corpus marks implicit_true spans separately; they are not
        # hallucinations under the chosen annotation policy.
        y=any(not label.get("implicit_true",False) for label in r["labels"])
        ref_tokens=set(rnke.content_tokens(ref+"\n"+PROMPT)); ans_tokens=set(rnke.content_tokens(answer))
        distance=len(ans_tokens-ref_tokens)/max(1,len(ans_tokens))
        groups[r["split"]].append((r["id"],r["source_id"],y,distance,ref,answer))
    if {r[1] for r in groups["train"]}&{r[1] for r in groups["test"]}:raise ValueError("source leakage")
    # Train-only threshold for matched lexical comparator.
    candidates=[i/100 for i in range(101)]
    threshold=max(candidates,key=lambda t:confusion((r[3]>t,r[2]) for r in groups["train"])["balanced_accuracy"])
    engine=rnke.AIHallucinationRecognitionEngine()
    predictions=[]
    for i,(rid,sid,y,d,ref,answer) in enumerate(groups["test"],1):
        cert=engine.evaluate(ref,PROMPT,answer,event_index=i)
        review=cert.technical_action["action"]!="COMMIT_OUTPUT"
        predictions.append((rid,sid,y,d>threshold,review))
    return {"source_commit":SOURCE_COMMIT,"engine_commit":ENGINE_COMMIT,"engine_sha256":sha(rnke.__file__),
            "script_sha256":sha(__file__),"source_sha256":sha(sources_path),"response_sha256":sha(responses_path),
            "python":sys.version.split()[0],"task":"Summary, quality=good, official test split, implicit_true-only excluded from positive label",
            "excluded":dict(excluded),"train_n":len(groups["train"]),"test_n":len(predictions),
            "train_sources":len({r[1] for r in groups["train"]}),"test_sources":len({r[1] for r in groups["test"]}),
            "threshold":threshold,"predictions_sha256":hashlib.sha256(json.dumps(predictions,separators=(",",":")).encode()).hexdigest(),
            "models":{"unchanged_rnke":confusion((r[4],r[2]) for r in predictions),
                      "lexical_novelty":confusion((r[3],r[2]) for r in predictions),
                      "review_all":confusion((True,r[2]) for r in predictions)}}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("sources",type=Path);p.add_argument("responses",type=Path)
    a=p.parse_args()
    if sys.version_info[:2]!=(3,12):raise RuntimeError("Python 3.12 required")
    print(json.dumps(run(a.sources,a.responses),indent=2,sort_keys=True))
