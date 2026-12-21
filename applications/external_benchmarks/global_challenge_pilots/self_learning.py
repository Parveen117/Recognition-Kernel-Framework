"""Contextual recognition learning from causally released recorded outcomes.

Python 3.12, standard library. Keeps the previous archive benchmark immutable.
Selects configuration by development loss only; all later paired targets remain.
"""
from __future__ import annotations

import argparse
from collections import namedtuple
from copy import deepcopy
import csv
from datetime import date, datetime, timedelta
import hashlib
import itertools
import json
from pathlib import Path

import benchmark as base

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "learning_manifest.json"
EXPERTS = ("persistence", "mean3", "mean7", "drift", "ewma20", "ewma50",
           "season_short", "season_long")
Record = namedtuple("Record", "origin target context forecasts observed phase")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def spec_and_data(directory):
    cfg = json.loads(PROTOCOL.read_text())
    for key, name in (("previous_manifest_sha256", "manifest.json"),
                      ("previous_certificate_sha256", "certificate.json"),
                      ("previous_runner_sha256", "benchmark.py")):
        base.require(sha(HERE/name) == cfg[key], "previous archive pin changed: "+name)
    legacy = json.loads((HERE/"manifest.json").read_text())
    for spec in legacy["datasets"]:
        yield "previously_scored_archive", spec, *base.read_archive(directory, spec, legacy["scale"])
    for spec in cfg["new_archives"]:
        yield "new_to_this_campaign", spec, *read_new(directory, spec)


def read_new(directory, spec):
    file = directory/spec["filename"]
    base.require(sha(file) == spec["sha256"], "source hash mismatch: "+spec["id"])
    values = {}
    previous = ""
    with file.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            stamp = date.fromisoformat(row["Date"]).isoformat()
            base.require(stamp > previous, "duplicate or unordered observation")
            previous = stamp
            if stamp < spec["end_exclusive"]:
                value = base.encode(row[spec["series"][0]], 1000)
                base.require(value is None or value == base.bounded(value, spec, 1000), "out-of-domain measurement")
                values[stamp] = value
    base.require(bool(values), "empty source")
    start, end = date.fromisoformat(min(values)), date.fromisoformat(max(values))
    times = [(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
    return times, [[values.get(t) for t in times]]


def relations(y, times, i, spec):
    h = spec["horizon"]
    current = y[i]
    former = y[i-h] if i >= h else None
    trend = ("unknown" if current is None or former is None else
             "up" if current > former else "down" if current < former else "flat")
    d = datetime.fromisoformat(times[i])
    # Origin label only: no unknown future calendar or measurement information.
    phase = (f"h{d.hour:02}" if spec["cadence"] == "hour" else
             f"w{d.weekday()}-q{(d.month-1)//3}" if spec["cadence"] in ("day", "trading row")
             else "annual")
    return trend, phase, (trend, phase)


def expert_row(times, y, i, j, model, spec):
    periods = {"day": (7, 365), "hour": (168, 8760),
               "trading row": (5, 252), "year": (2, 5)}[spec["cadence"]]
    predictions = [model[k] for k in EXPERTS[:6]]
    for p in periods:
        k = j-p
        seasonal = y[k] if 0 <= k <= i else None
        predictions.append(None if y[i] is None else
                           base.bounded(seasonal, spec, 1000) if seasonal is not None else y[i])
    if j >= len(y):
        return Record(i, j, relations(y, times, i, spec), tuple(predictions), None, "shadow")
    phase = ("holdout" if times[j] >= spec["holdout_start"] else
             "development" if times[j] >= spec["development_start"] else "training")
    return Record(i, j, relations(y, times, i, spec), tuple(predictions), y[j], phase)


def records(times, y, spec):
    base.require(len(times) == len(y), "series length mismatch")
    output = []
    for i, (j, model) in enumerate(base.causal_forecasts(y, spec, 1000, [0])):
        if j >= len(y):
            break
        output.append(expert_row(times,y,i,j,model,spec))
    return output


def vector_loss(pred, actual, metric):
    return tuple(abs(v-actual)**(2 if metric == "Brier" else 1) for v in pred)


class Learner:
    """Finite retained error carrier, globally and conditional on observed relations."""
    def __init__(self, mode, alpha, size, prior):
        self.mode, self.alpha, self.size, self.prior = mode, alpha, size, prior
        self.global_state = None
        self.context = {}
        self.updates = 0

    def key(self, context):
        return context[{"trend": 0, "phase": 1, "joint": 2}[self.mode]]

    def smooth(self, old, loss):
        return loss if old is None else tuple(base.rounded((100-self.alpha)*a+self.alpha*b, 100)
                                               for a,b in zip(old, loss, strict=True))

    def update(self, record, metric):
        if record.observed is None or record.forecasts[0] is None:
            return
        loss = vector_loss(record.forecasts, record.observed, metric)
        self.global_state = self.smooth(self.global_state, loss)
        self.updates += 1
        if self.mode != "global":
            key = self.key(record.context)
            count, state = self.context.get(key, (0, None))
            self.context[key] = count+1, self.smooth(state, loss)

    def predict(self, record, strength=100):
        if record.forecasts[0] is None:
            return None
        # Exact zero-reading: no acquired relation contributes to the forecast.
        origin = record.forecasts[0]
        if strength == 0 or self.global_state is None:
            return origin
        scores = self.global_state
        if self.mode != "global":
            count, local = self.context.get(self.key(record.context), (0, None))
            if local is not None:
                scores = tuple(base.rounded(self.prior*g+count*v, self.prior+count)
                               for g,v in zip(scores, local, strict=True))
        order = sorted(range(len(scores)), key=lambda i: (scores[i], i))[:self.size]
        weights = (1,) if self.size == 1 else (4, 2, 1)
        selected = base.rounded(sum(record.forecasts[i]*w for i,w in zip(order, weights, strict=True)), sum(weights))
        return origin + base.rounded(strength*(selected-origin), 100)

    def state(self):
        # Convert structured keys to one canonical record, rather than using a
        # lossy string concatenation as an identifier.
        contexts = [[key, n, losses] for key, (n, losses) in self.context.items()]
        return {"mode": self.mode, "alpha": self.alpha, "ensemble_size": self.size,
                "prior": self.prior, "updates": self.updates, "global_loss": self.global_state,
                "contexts": sorted(contexts, key=lambda row: base.canonical(row[0]))}


def restore(state, expected_sha):
    """Restore a verified training checkpoint without reinitializing weights."""
    base.require(base.digest(state)==expected_sha, "checkpoint hash mismatch")
    base.require(state["mode"] in ("global","trend","phase","joint")
                 and state["alpha"] in (2,10,30) and state["ensemble_size"] in (1,3)
                 and state["prior"]==16, "unsupported checkpoint configuration")
    model = Learner(state["mode"],state["alpha"],state["ensemble_size"],state["prior"])
    model.updates = state["updates"]
    model.global_state = None if state["global_loss"] is None else tuple(state["global_loss"])
    for key,count,losses in state["contexts"]:
        key = tuple(key) if isinstance(key,list) else key
        base.require(key not in model.context, "duplicate context")
        model.context[key] = (count,tuple(losses))
    base.require(base.digest(model.state())==expected_sha, "restored state mismatch")
    return model


def loss(prediction, observed, metric):
    return abs(prediction-observed)**(2 if metric == "Brier" else 1)


def mature(learner, rows, i, h, metric, lower=0):
    # Outcome for record at origin i-h is now visible, never before.
    if i-h >= lower:
        learner.update(rows[i-h], metric)


def fit_configuration(rows, spec, cfg):
    h, metric = spec["horizon"], spec["metric"]
    candidates = list(itertools.product(cfg["context_modes"], cfg["loss_ewma_alpha_percent"], cfg["ensemble_sizes"]))
    global_configs = list(itertools.product(["global"], cfg["loss_ewma_alpha_percent"], cfg["ensemble_sizes"]))
    all_configs = global_configs+candidates
    models = [Learner(*c, cfg["context_prior_count"]) for c in all_configs]
    losses = [0]*len(models)
    static = [0]*len(EXPERTS)
    paired = 0
    first_holdout_origin = next(i for i,row in enumerate(rows) if row.phase == "holdout")
    purged = 0
    for i, row in enumerate(rows):
        if i >= first_holdout_origin:
            break
        for model in models:
            mature(model, rows, i, h, metric)
        if row.phase != "development" or row.observed is None or row.forecasts[0] is None:
            continue
        # Configuration must be frozen before the first holdout ISSUE,
        # not merely before its outcome. Purge overlapping development labels.
        if row.target >= first_holdout_origin:
            purged += 1
            continue
        paired += 1
        for j, v in enumerate(row.forecasts):
            static[j] += loss(v, row.observed, metric)
        for k, m in enumerate(models):
            losses[k] += loss(m.predict(row), row.observed, metric)
    base.require(paired > 0, "no development targets")
    split = len(global_configs)
    gi = min(range(split), key=lambda i: (losses[i], i))
    ci = min(range(split, len(models)), key=lambda i: (losses[i], i))
    si = min(range(len(static)), key=lambda i: (static[i], i))
    return {"selected_global": all_configs[gi], "selected_context": all_configs[ci], "selected_static": EXPERTS[si],
            "development_paired": paired, "development_purged_at_issue_boundary": purged, "first_holdout_origin_position": first_holdout_origin, "development_loss_numerator": {
                "static": dict(zip(EXPERTS, static, strict=True)),
                "learners": [{"configuration": c, "loss": l, "matured_updates": m.updates}
                             for c,l,m in zip(all_configs, losses, models, strict=True)]}}


def evaluate(rows, spec, cfg, selection):
    h, metric = spec["horizon"], spec["metric"]
    start = next(i for i,row in enumerate(rows) if row.phase=="holdout")
    checkpoints = {p: (start*p)//100 for p in cfg["checkpoint_percent"]}
    frozen = {}
    online = Learner(*selection["selected_context"], cfg["context_prior_count"])
    global_online = Learner(*selection["selected_global"], cfg["context_prior_count"])
    cold = Learner(*selection["selected_context"], cfg["context_prior_count"])
    keys = ["zero_persistence", "static_selected", "global_online", "context_online",
            "context_cold_online"]+[f"context_frozen_{p}" for p in checkpoints]
    totals = dict.fromkeys(keys, 0)
    paired = planned = missing_observed = missing_origin = 0
    hasher = hashlib.sha256()
    present = EXPERTS.index(selection["selected_static"])
    for i, row in enumerate(rows):
        mature(online, rows, i, h, metric)
        mature(global_online, rows, i, h, metric)
        for p, j in checkpoints.items():
            if i == j:
                frozen[p] = deepcopy(online)
        if i < start:
            continue
        mature(cold, rows, i, h, metric, lower=start)
        planned += 1
        preds = {"zero_persistence": online.predict(row, 0), "static_selected": row.forecasts[present],
                 "global_online": global_online.predict(row), "context_online": online.predict(row),
                 "context_cold_online": cold.predict(row)}
        preds.update((f"context_frozen_{p}", m.predict(row)) for p,m in frozen.items())
        if row.observed is None:
            missing_observed += 1
        elif row.forecasts[0] is None:
            missing_origin += 1
        else:
            paired += 1
            for key in keys:
                totals[key] += loss(preds[key], row.observed, metric)
        hasher.update(base.canonical([row.origin, row.target, row.context, row.forecasts, row.observed, preds])+b"\n")
    base.require(planned == paired+missing_observed+missing_origin and paired > 0, "invalid holdout coverage")
    return {"planned": planned, "paired": paired, "missing_observed": missing_observed,
            "missing_origin": missing_origin, "loss_numerator": totals,
            "loss_denominator": paired*1000**(2 if metric=="Brier" else 1),
            "record_sha256": hasher.hexdigest(),
            "frozen_checkpoints": {str(p): {"origin_position": checkpoints[p], "state": m.state(),
                                         "state_sha256": base.digest(m.state())} for p,m in frozen.items()},
            "final_context_state": online.state(), "final_context_state_sha256": base.digest(online.state()),
            "online_updates": online.updates, "cold_online_updates": cold.updates,
            "global_online_updates": global_online.updates}


def run(directory):
    cfg = json.loads(PROTOCOL.read_text())
    base.require(cfg["checkpoint_percent"] == [25,50,100], "unsupported checkpoint schedule")
    result = {"schema": "recognition-context-learning-v1", "protocol_sha256": sha(PROTOCOL),
              "runner_sha256": sha(Path(__file__)), "prior_runner_sha256": sha(HERE/"benchmark.py"),
              "results": []}
    for vintage, spec, times, series in spec_and_data(directory):
        for name, y in zip(spec["series"], series, strict=True):
            r = records(times, y, spec)
            selection = fit_configuration(r, spec, cfg)
            evaluated = evaluate(r, spec, cfg, selection)
            result["results"].append({"dataset": spec["id"], "series": name, "vintage": vintage,
                                      "unit": spec["unit"], "metric": spec["metric"], "source_sha256": spec["sha256"],
                                      "first": times[0], "last": times[-1],
                                      "development_start": spec["development_start"], "holdout_start": spec["holdout_start"],
                                      "selection": selection, "holdout": evaluated})
    result["certificate_sha256"] = base.digest(result)
    return json.loads(base.canonical(result))


def shadow(directory, certificate, dataset, name):
    """Continue a verified model to the last observed origin, without live action."""
    result = json.loads(certificate.read_text())
    base.require(result == run(directory), "learning certificate replay mismatch")
    item = next(r for r in result["results"] if r["dataset"]==dataset and r["series"]==name)
    trainer = restore(item["holdout"]["final_context_state"],item["holdout"]["final_context_state_sha256"])
    _,spec,times,series = next(x for x in spec_and_data(directory) if x[1]["id"]==dataset)
    y = series[spec["series"].index(name)]
    rows = records(times,y,spec)
    h = spec["horizon"]
    old = trainer.updates
    # The last h already-issued forecasts mature after the last scored origin.
    for i in range(len(rows),len(y)):
        mature(trainer,rows,i,h,spec["metric"])
    j, model = list(base.causal_forecasts(y,spec,1000,[0]))[-1]
    pending = expert_row(times,y,len(y)-1,j,model,spec)
    return {"mode":"archive-shadow-only","dataset":dataset,"series":name,"origin":times[-1],
            "lead_rows":h,"unit":spec["unit"],"scale":1000,
            "source_sha256":spec["sha256"],"certificate_sha256":result["certificate_sha256"],
            "restored_updates":old,"additional_matured_updates":trainer.updates-old,
            "final_state_sha256":base.digest(trainer.state()),"persistence":pending.forecasts[0],
            "learned":trainer.predict(pending),"committed":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["train", "verify", "shadow"])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--certificate", type=Path, default=HERE/"learning_certificate.json")
    parser.add_argument("--dataset")
    parser.add_argument("--series")
    args = parser.parse_args()
    if args.command=="shadow":
        base.require(args.dataset and args.series, "dataset and series required")
        print(json.dumps(shadow(args.data,args.certificate,args.dataset,args.series),indent=2))
        return
    result = run(args.data)
    if args.command=="verify":
        base.require(result == json.loads(args.certificate.read_text()), "learning certificate replay mismatch")
        print("PASS", result["certificate_sha256"])
    else:
        with args.certificate.open("x", encoding="utf-8") as out:
            out.write(json.dumps(result, separators=(",",":"), sort_keys=True)+"\n")
        print(result["certificate_sha256"])


if __name__ == "__main__":
    main()
