"""Reconcile the original five test traces and rerun their block decisions without WEEK."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from threadpoolctl import threadpool_limits

from archive import CFG, HERE, legacy_forecasts, read, digest
from learner import BLOCK, PERSIST, WEEK, Trial, decide, discover, examples, features
from replay import check, summarize


class WithoutWeekly:
    """Reuse the same fitted shadows. Recompute all later decisions and active losses."""
    def __init__(self):
        self.active = PERSIST
        self.trial_rule = None
        self.totals = [0]*4
        self.n = 0
        self.pending = None

    def issue(self, history, trial, predictions, review):
        if review is not None:
            if self.trial_rule is not None and self.trial_rule != WEEK:
                costs = self.totals.copy()
                costs[2] = max(costs)+1
                self.active, _ = decide(self.active, self.trial_rule, costs, self.n)
            self.n, self.totals, self.trial_rule = 0, [0]*4, trial.shadow
        if predictions is None:
            return None
        value = self.active.level(history, features(history))
        if self.trial_rule is not None:
            self.pending = (value, predictions["persistence"], predictions["weekly"],
                            predictions["immediate"])
        return value

    def settle(self, actual):
        if self.pending is not None and actual is not None:
            self.n += 1
            self.totals = [a+abs(p-actual) for a, p in zip(self.totals, self.pending, strict=True)]
        self.pending = None


def analyze(dates, y, frozen, old):
    start = dates.index(CFG["test_start"])-BLOCK
    config, legacy = legacy_forecasts(dates, y, start)
    trial, control = Trial(frozen), WithoutWeekly()
    by_route = defaultdict(lambda: dict(days=0, vs_persistence=0, vs_ridge=0))
    blocks, events, cost, changed = [], [], 0, 0
    for t in range(start, len(y)):
        prefix = y[:t]
        f, status, review = trial.issue(prefix, legacy[t])
        ablated = control.issue(prefix, trial, f, review)
        test = t >= start+BLOCK
        route = trial.active.name
        issue = dict(day=dates[t], stage="test" if test else "shadow",
                     status=status, route=route, forecast=f, review=review)
        actual = y[t]
        events.append((issue, actual))
        if test and review and route == "weekly":
            blocks.append(dict(first=dates[t], last=dates[t], previous_losses=review["losses"],
                               previous_pairs=review["paired"], vs_persistence=0, vs_ridge=0))
        if test and actual is not None and f is not None:
            cost += abs(ablated-actual)
            changed += int(ablated != f["gated"])
            bucket = by_route[route]
            bucket["days"] += 1
            for key in ["persistence", "ridge"]:
                excess = abs(f["gated"]-actual)-abs(f[key]-actual)
                bucket["vs_"+key] += excess
                if route == "weekly":
                    blocks[-1]["vs_"+key] += excess
                    blocks[-1]["last"] = dates[t]
        trial.settle(actual)
        control.settle(actual)
    check(summarize(config, events)[0], old)
    for key in ["persistence", "ridge"]:
        sums = old["total_abs_milli_mu"]
        check(sum(b["vs_"+key] for b in by_route.values()), sums["gated"]-sums[key])
    return dict(by_route=dict(by_route), weekly_blocks=blocks,
                ablated_total=cost, changed_predictions=changed,
                ablated_mae=round(cost/old["paired"]/1000, 6))


def diagnose(directory):
    dates, data, german = read(directory)
    source = HERE/"certificate.json"
    v1 = json.loads(source.read_text())
    frozen = discover(*examples(german))
    sites = {k: analyze(dates, data[k], frozen, v1["sites"][k]) for k in CFG["primary"]}
    count = sum(v1["sites"][k]["paired"] for k in sites)
    return dict(v1_sha256=digest(source), script_sha256=digest(HERE/"diagnose.py"),
                units="integer 0.001 MU except MAE in MU. Positive excess is a v1 loss.",
                sites=sites, pairs=count,
                ablated_mae=round(sum(v["ablated_total"] for v in sites.values())/count/1000, 6))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        result = diagnose(args.data)
    if args.write:
        with args.write.open("x") as out:
            json.dump(result, out, sort_keys=True, indent=2)
            out.write("\n")
    else:
        check(result, json.loads((HERE/"diagnosis.json").read_text()))
    print("Reconciled v1. Recomputed MAE without weekly fallback", result["ablated_mae"])
