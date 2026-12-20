"""Scoped role-sensitive, four-state evidence gate. No model or network required."""
from dataclasses import dataclass, asdict
import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

@dataclass(frozen=True)
class Frame:
    agent: str
    verb: str
    patient: str
    polarity: bool = True
    tense: str = "past"

    def relation(self):
        return self.agent, self.verb, self.patient, self.tense

@dataclass(frozen=True)
class Evidence:
    id: str
    authority: str
    frame: Frame
    elided: bool = False

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

NP = r"\(NP \(DT [Tt]he\) \(NN(?:S)? ([a-z]+)\)\)"
ACTIVE = re.compile(r"\(ROOT \(S " + NP + r" \(VP \(VBD ([a-z]+)\) " + NP + r"\) \(\. \.\)\)\)")
PASSIVE = re.compile(r"\(ROOT \(S " + NP + r" \(VP \(VBD (?:was|were)\)( \(RB not\))? \(VP \(VBN ([a-z]+)\) \(PP \(IN by\) " + NP + r"\)\)\) \(\. \.\)\)\)")
# Restricted regular verbs and explicit irregular participle-to-past mappings.
IRREGULAR = {"seen":"saw","known":"knew","taken":"took","given":"gave",
             "paid":"paid","made":"made","found":"found","heard":"heard",
             "met":"met","told":"told","taught":"taught","caught":"caught",
             "left":"left","held":"held","led":"led","read":"read","hit":"hit",
             "hurt":"hurt","sent":"sent","bought":"bought","sought":"sought",
             "shown":"showed","chosen":"chose","written":"wrote","driven":"drove",
             "forgotten":"forgot","eaten":"ate","beaten":"beat","understood":"understood",
             "run":"ran","built":"built","lost":"lost","won":"won","sold":"sold"}

def parse_frame(surface, tree):
    """Use provided constituency parse; refuse unhandled constructions or mismatches."""
    leaves = re.findall(r"\([^()\s]+ ([^()\s]+)\)", tree)
    if " ".join(leaves).lower() != " ".join(surface.split()).lower():
        return None
    if m := ACTIVE.fullmatch(tree):
        agent, verb, patient = m.groups()
        return Frame(agent, verb, patient)
    if m := PASSIVE.fullmatch(tree):
        patient, neg, participle, agent = m.groups()
        verb = IRREGULAR.get(participle, participle if participle.endswith("ed") else None)
        if verb is not None:
            return Frame(agent, verb, patient, not bool(neg))
    return None

def gate(claim, records, authorities):
    """Support and refutation are independently witnessed; never infer one from absence."""
    records = sorted(records, key=lambda e:e.id)
    if len({e.id for e in records}) != len(records) or any(not e.id for e in records):
        raise ValueError("evidence IDs must be unique and nonempty")
    authorities = sorted(set(authorities))
    support, refute, pending, untrusted = [], [], [], []
    for e in records:
        if e.authority not in authorities or not e.authority:
            untrusted.append(e.id)
            continue
        if e.frame.relation() != claim.relation():
            continue
        if e.elided:
            pending.append(e.id)
        elif e.frame.polarity == claim.polarity:
            support.append(e.id)
        else:
            refute.append(e.id)
    state = {(True,False):"support_only",(False,True):"refute_only",
             (True,True):"both",(False,False):"neither"}[bool(support),bool(refute)]
    action = ("review" if pending or untrusted else {
        "support_only":"admit_scoped","refute_only":"refute_scoped",
        "both":"review_conflict","neither":"abstain"}[state])
    body = dict(claim=asdict(claim),records=[asdict(e) for e in records],
                authorities=authorities,state=state,action=action,
                support_ids=support,refute_ids=refute,carried_obligations=pending,
                undeclared_authority_ids=untrusted)
    return dict(body,sha256=digest(body))

def evaluate(hans, predictions):
    rows = list(csv.DictReader(open(hans,encoding="utf-8"),delimiter="\t"))
    bert = {r["pairID"]:r["gold_label"] for r in csv.DictReader(open(predictions,encoding="utf-8"))}
    ids = {r["pairID"] for r in rows}
    if len(ids)!=len(rows) or ids!=set(bert):
        raise ValueError("prediction alignment failure")
    counts = Counter()
    by_case = defaultdict(Counter)
    traces = []
    authority = "HANS:premise"
    for r in rows:
        p = parse_frame(r["sentence1"],r["sentence1_parse"])
        h = parse_frame(r["sentence2"],r["sentence2_parse"])
        gold = r["gold_label"]=="entailment"
        b = bert[r["pairID"]]=="entailment"
        counts["total"] += 1
        counts["historical_bert_correct_all"] += b==gold
        case=by_case[r["subcase"]]
        case["total"]+=1
        if p is None or h is None:
            continue
        proof=gate(h,[Evidence(r["pairID"],authority,p)],[authority])
        pred=proof["action"]=="admit_scoped"
        lexical=set(r["sentence2"].lower().split())<=set(r["sentence1"].lower().split())
        for c in (counts,case):
            c["covered"] += 1
            c["entailment"] += gold
            c["nonentailment"] += not gold
            c["role_correct"] += pred==gold
            c["lexical_correct"] += lexical==gold
            c["historical_bert_correct"] += b==gold
            c["role_false_support"] += pred and not gold
            c["lexical_false_support"] += lexical and not gold
            c["historical_bert_false_support"] += b and not gold
        traces.append((r["pairID"],gold,pred,lexical,b,proof["sha256"]))
    return {"dataset":"HANS (synthetic linguistic challenge; supplied constituency parses)",
            "source_revision":"7299f6f657089ce06a0f98e7e81f8d0f5b7741ce",
            "dataset_sha256":hashlib.sha256(Path(hans).read_bytes()).hexdigest(),
            "historical_bert_predictions_sha256":hashlib.sha256(Path(predictions).read_bytes()).hexdigest(),
            "counts":dict(counts),"subcases":{k:dict(v) for k,v in sorted(by_case.items())},
            "prediction_trace_sha256":digest(traces)}

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("hans")
    ap.add_argument("predictions")
    args=ap.parse_args()
    print(json.dumps(evaluate(args.hans,args.predictions),indent=2,sort_keys=True))
