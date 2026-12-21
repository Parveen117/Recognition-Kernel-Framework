"""Transfer dimensionless reliability relations across archived electricity series.

Python 3.12, exact integer rank losses and fixed-point predictions.
A source-only development selection is frozen before either target begins.
"""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
import csv
from datetime import date, datetime, timedelta, timezone
import itertools
import json
from pathlib import Path

import benchmark as base
import self_learning as prior

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "transfer_manifest.json"
SCALE = 1000
EXPERTS = prior.EXPERTS
N = len(EXPERTS)


def ranks(forecasts, outcome):
    """Midrank of absolute error, in half-rank units, scaled by 1000."""
    errors = tuple(abs(x-outcome) for x in forecasts)
    return tuple(SCALE*(2*sum(y<x for y in errors)+sum(y==x for y in errors)-1)
                 for x in errors)


def key_for(context, mode):
    trend, phase, _ = context
    weekday, quarter = phase.split("-")
    return {"trend": trend, "weekday": weekday, "weekday_trend": (weekday,trend),
            "phase": (weekday,quarter), "joint": (weekday,quarter,trend)}[mode]


class RankState:
    """Dimensionless global and complementary context-ranked expert histories."""
    def __init__(self, mode, alpha, size, local_prior):
        self.mode, self.alpha, self.size, self.local_prior = mode, alpha, size, local_prior
        self.global_rank = None
        self.local = {}
        self.updates = 0

    def smooth(self, old, new):
        return new if old is None else tuple(
            base.rounded((100-self.alpha)*a+self.alpha*b,100)
            for a,b in zip(old,new,strict=True))

    def update(self, row):
        if row.observed is None or row.forecasts[0] is None:
            return
        r = ranks(row.forecasts,row.observed)
        self.global_rank = self.smooth(self.global_rank,r)
        self.updates += 1
        if self.mode != "global":
            key = key_for(row.context,self.mode)
            count,value = self.local.get(key,(0,None))
            self.local[key] = count+1,self.smooth(value,r)

    def scores(self, row):
        if self.global_rank is None:
            return None,0
        if self.mode == "global":
            return self.global_rank,self.updates
        count,vector = self.local.get(key_for(row.context,self.mode),(0,None))
        if vector is None:
            return self.global_rank,0
        return tuple(base.rounded(self.local_prior*g+count*v,self.local_prior+count)
                     for g,v in zip(self.global_rank,vector,strict=True)),count

    def predict(self, row, source=None, strength=0):
        if row.forecasts[0] is None:
            return None
        score,count = self.scores(row)
        if source is not None and strength:
            base.require(source.mode==self.mode and source.size==self.size,"different relation carrier")
            upstream,_ = source.scores(row)
            if upstream is not None:
                score = upstream if score is None or not count else tuple(
                    base.rounded(strength*a+count*b,strength+count)
                    for a,b in zip(upstream,score,strict=True))
        if score is None:
            return row.forecasts[0]
        selected = sorted(range(N),key=lambda i:(score[i],i))[:self.size]
        weights = (1,) if self.size==1 else (4,2,1)
        return base.rounded(sum(row.forecasts[i]*w for i,w in zip(selected,weights,strict=True)),sum(weights))

    def state(self):
        entries = [[k,n,v] for k,(n,v) in self.local.items()]
        return {"mode":self.mode,"alpha":self.alpha,"size":self.size,"local_prior":self.local_prior,
                "updates":self.updates,"global_rank":self.global_rank,
                "local":sorted(entries,key=lambda x:base.canonical(x[0]))}


def state_for(config,cfg):
    return RankState(*config,cfg["context_prior_count"])


def issuer_records(times,values,spec):
    return prior.records(times,values,spec)


def load_source(directory,cfg):
    for key,name in (("previous_runner_sha256","self_learning.py"),
                     ("previous_protocol_sha256","learning_manifest.json"),
                     ("previous_certificate_sha256","learning_certificate.json")):
        base.require(prior.sha(HERE/name)==cfg[key],"previous pin changed: "+name)
    protocol = json.loads((HERE/"learning_manifest.json").read_text())
    spec = next(x for x in protocol["new_archives"] if x["id"]==cfg["source"]["id"])
    spec = dict(spec,development_start=cfg["source"]["development_start"],
                end_exclusive=cfg["source"]["end_exclusive"],holdout_start=cfg["source"]["end_exclusive"])
    times,series = prior.read_new(directory,spec)
    return spec,times,series[0]


def read_target(directory,spec):
    path = directory/spec["filename"]
    base.require(prior.sha(path)==spec["sha256"],"source hash mismatch: "+spec["id"])
    minutes = spec["interval_minutes"]
    base.require(minutes in (30,60),"invalid interval")
    slots = defaultdict(dict)
    seen,last = set(),None
    with path.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            stamp = datetime.fromisoformat(row[spec["timestamp_column"]])
            base.require(stamp.tzinfo is not None,"timestamp without timezone")
            stamp = stamp.astimezone(timezone.utc)
            base.require(last is None or stamp>last,"unordered or duplicate interval")
            last = stamp
            base.require(stamp.second==stamp.microsecond==0 and stamp.minute%minutes==0,
                         "timestamp is off interval lattice")
            label = stamp.date().isoformat()
            if not spec["start"]<=label<spec["end_exclusive"]:
                continue
            position = (stamp.hour*60+stamp.minute)//minutes
            base.require((label,position) not in seen,"duplicate slot")
            seen.add((label,position))
            value = base.encode(row[spec["reading_column"]],SCALE)
            base.require(value is None or value>=0,"invalid negative demand")
            slots[label][position] = value
    start,end = date.fromisoformat(spec["start"]),date.fromisoformat(spec["end_exclusive"])
    times = [(start+timedelta(days=i)).isoformat() for i in range((end-start).days)]
    expected = set(range(1440//minutes))
    values = []
    for t in times:
        v = slots[t]
        complete = set(v)==expected and all(x is not None for x in v.values())
        values.append(base.rounded(sum(v.values()),len(expected)) if complete else None)
    base.require(any(v is not None for v in values),"empty target")
    return times,values


def train_source(rows,cfg):
    global_configs = list(itertools.product(["global"],cfg["alpha_percent"],cfg["ensemble_sizes"]))
    context_configs = list(itertools.product(cfg["context_modes"],cfg["alpha_percent"],cfg["ensemble_sizes"]))
    configs = global_configs+context_configs
    models = [state_for(c,cfg) for c in configs]
    losses = [0]*len(models)
    static = [0]*N
    paired = 0
    for i,row in enumerate(rows):
        if i:
            for model in models:
                model.update(rows[i-1])
        if row.phase!="development" or row.observed is None or row.forecasts[0] is None:
            continue
        paired += 1
        for j,value in enumerate(row.forecasts):
            static[j] += abs(value-row.observed)
        for j,model in enumerate(models):
            losses[j] += abs(model.predict(row)-row.observed)
    # Last already issued forecast's archived outcome is known at the end of
    # the source period. Freeze before using any target record.
    for model in models:
        model.update(rows[-1])
    base.require(paired>0,"empty source development cohort")
    n = len(global_configs)
    gi = min(range(n),key=lambda i:(losses[i],i))
    ci = min(range(n,len(models)),key=lambda i:(losses[i],i))
    si = min(range(N),key=lambda i:(static[i],i))
    selection = {"global_config":configs[gi],"context_config":configs[ci],"static_expert":EXPERTS[si],
                 "development_paired":paired,"development_static_loss":dict(zip(EXPERTS,static,strict=True)),
                 "development_configurations":[{"config":c,"loss":l,"updates":m.updates}
                                               for c,l,m in zip(configs,losses,models,strict=True)],
                 "global_state":models[gi].state(),"context_state":models[ci].state()}
    return selection,models[gi],models[ci]


def score_target(rows,cfg,selection,source_global,source_context,trace=False):
    """All variants predicted on same origins; only earlier target labels train."""
    cold = state_for(selection["context_config"],cfg)
    target_global = state_for(selection["global_config"],cfg)
    # A single cold state updates irrespective of whether source transfer is
    # used, making the strength=0 specialization exactly the cold model.
    strength = cfg["transfer_prior_count"]
    keys = ("persistence","weekly","source_static","source_global_frozen","source_context_frozen",
            "target_global_online","target_context_cold","transfer_warm","transfer_gate")
    windows = [str(p) for p in cfg["prefix_days"]]+["all"]
    scores = {w:{"planned":0,"paired":0,"missing_origin":0,"missing_outcome":0,
                 "loss_numerator":dict.fromkeys(keys,0),"gate_warm":0} for w in windows}
    gate_history = deque(maxlen=cfg["gate_window"])
    records_hash = __import__("hashlib").sha256()
    old_predictions = None
    receipt = []
    si = EXPERTS.index(selection["static_expert"])
    for i,row in enumerate(rows):
        if i:
            matured = rows[i-1]
            cold.update(matured)
            target_global.update(matured)
            if matured.observed is not None and old_predictions["persistence"] is not None:
                gate_history.append(abs(old_predictions["transfer_warm"]-matured.observed)
                                    -abs(old_predictions["target_context_cold"]-matured.observed))
        gate_warm = len(gate_history)<cfg["gate_min_matured"] or sum(gate_history)<=0
        raw = row.forecasts
        pred = {"persistence":raw[0],"weekly":raw[EXPERTS.index("season_short")],
                "source_static":raw[si],"source_global_frozen":source_global.predict(row),
                "source_context_frozen":source_context.predict(row),"target_global_online":target_global.predict(row),
                "target_context_cold":cold.predict(row),"transfer_warm":cold.predict(row,source_context,strength)}
        base.require(cold.predict(row,source_context,0)==pred["target_context_cold"],"zero-transfer violation")
        pred["transfer_gate"] = pred["transfer_warm" if gate_warm else "target_context_cold"]
        for w in windows:
            if w!="all" and i>=int(w):
                continue
            score=scores[w]
            score["planned"]+=1
            if row.observed is None:
                score["missing_outcome"]+=1
            elif raw[0] is None:
                score["missing_origin"]+=1
            else:
                score["paired"]+=1
                score["gate_warm"]+=int(gate_warm)
                for k in keys:
                    score["loss_numerator"][k]+=abs(pred[k]-row.observed)
        record = [row.origin,row.target,row.context,raw,row.observed,pred,gate_warm]
        records_hash.update(base.canonical(record)+b"\n")
        if trace:
            receipt.append(record)
        old_predictions=pred
    for score in scores.values():
        base.require(score["planned"]==score["paired"]+score["missing_origin"]+score["missing_outcome"],"coverage mismatch")
        score["loss_denominator"]=SCALE*score["paired"]
    return {"windows":scores,"record_sha256":records_hash.hexdigest(),"matured_target_updates":cold.updates,
            "target_context_state_sha256":base.digest(cold.state()),
            "source_context_state_sha256":base.digest(source_context.state()),
            "source_global_state_sha256":base.digest(source_global.state()),
            **({"trace":receipt} if trace else {})}


def run(directory):
    cfg=json.loads(PROTOCOL.read_text())
    spec,times,y=load_source(directory,cfg)
    base.require(times[-1]<min(t["start"] for t in cfg["targets"]),"source overlaps target dates")
    rows=issuer_records(times,y,spec)
    selection,source_global,source_context=train_source(rows,cfg)
    out={"schema":"recognition-relation-transfer-v1","protocol_sha256":prior.sha(PROTOCOL),
         "runner_sha256":prior.sha(Path(__file__)),"source":{"archive_sha256":spec["sha256"],
         "first":times[0],"last":times[-1],"selection":selection,
         "global_state_sha256":base.digest(source_global.state()),
         "context_state_sha256":base.digest(source_context.state())},"targets":[]}
    for target in cfg["targets"]:
        times,values=read_target(directory,target)
        tspec={"horizon":1,"cadence":"day","metric":"MAE","lower_bound":0,
               "development_start":target["start"],"holdout_start":target["start"]}
        rowset=issuer_records(times,values,tspec)
        result=score_target(rowset,cfg,selection,source_global,source_context)
        base.require(result["source_context_state_sha256"]==out["source"]["context_state_sha256"]
                     and result["source_global_state_sha256"]==out["source"]["global_state_sha256"],"source state changed")
        out["targets"].append({"id":target["id"],"unit":target["unit"],"archive_sha256":target["sha256"],
                               "first":times[0],"last":times[-1],"complete_days":sum(v is not None for v in values),
                               "first_day_is_origin_only":True,"evaluation":result})
    out["certificate_sha256"]=base.digest(out)
    return json.loads(base.canonical(out))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["train","verify"])
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--certificate",type=Path,default=HERE/"transfer_certificate.json")
    args=parser.parse_args()
    result=run(args.data)
    if args.command=="verify":
        base.require(result==json.loads(args.certificate.read_text()),"transfer replay mismatch")
        print("PASS",result["certificate_sha256"])
    else:
        with args.certificate.open("x",encoding="utf-8") as stream:
            stream.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
        print(result["certificate_sha256"])


if __name__=="__main__":
    main()
