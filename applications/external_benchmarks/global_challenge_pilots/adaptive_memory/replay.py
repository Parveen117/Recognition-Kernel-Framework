"""Archive-only replay. Use --fetch for pinned input files and --verify for a clean rerun."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from archive import CFG, HERE, LOCK, digest, fetch, legacy_forecasts, read
from learner import BLOCK, Trial, discover, examples

MODELS = ["gated"] + CFG["comparators"]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def replay_site(dates, values, frozen):
    first = dates.index(CFG["test_start"])
    start = first - BLOCK
    config, legacy = legacy_forecasts(dates, values, start)
    trial = Trial(frozen)
    events = []
    for t in range(start, len(dates)):
        preds, status, review = trial.issue(values[:t], legacy[t])
        if preds is not None and set(preds) != set(MODELS):
            raise ValueError("missing comparator")
        issue = dict(day=dates[t], stage="shadow" if t < first else "test",
                     status=status, route=trial.active.name, forecast=preds, review=review)
        events.append((issue, values[t]))
        trial.settle(values[t])
    return config, events


def summarize(config, events):
    issued, settled = sha256(), sha256()
    actions, statuses, routes = Counter(), Counter(), Counter()
    losses = []
    for issue, actual in events:
        issued.update((canonical(issue)+"\n").encode())
        settled.update((canonical([issue["day"], actual])+"\n").encode())
        if issue["stage"] != "test":
            continue
        if issue["review"]:
            actions[issue["review"]["action"]] += 1
        statuses[issue["status"]] += 1
        preds = issue["forecast"]
        if preds is not None:
            routes[issue["route"]] += 1
        if preds is None or actual is None:
            losses.append([np.nan]*len(MODELS))
        else:
            losses.append([abs(preds[m]-actual) for m in MODELS])
    matrix = np.asarray(losses, dtype=float)
    complete = matrix[np.isfinite(matrix).all(axis=1)]
    if not len(complete):
        raise ValueError("no paired days")
    total = complete.sum(axis=0).astype(int).tolist()
    return dict(planned=len(losses), issued=sum(routes.values()), paired=len(complete),
                actions=dict(actions), statuses=dict(statuses), routes=dict(routes),
                legacy_config=list(config), issue_sha256=issued.hexdigest(),
                truth_sha256=settled.hexdigest(), total_abs_milli_mu=dict(zip(MODELS, total)),
                mae_mu={m: round(v/len(complete)/1000, 6) for m, v in zip(MODELS, total)}), matrix


def panel(losses):
    # One date draw for the entire panel. Never count correlated states as independent trials.
    full = np.stack(losses)
    common = np.isfinite(full).all(axis=(0, 2))
    n = len(common)
    if not common.any():
        raise ValueError("no common series dates")
    daily = full.mean(axis=0)/1000
    mean = daily[common].mean(axis=0)
    delta = daily[:, :1] - daily[:, 1:]
    rng = np.random.default_rng(20261222)
    starts = rng.integers(n, size=(2000, (n+13)//14))
    indices = ((starts[:, :, None]+np.arange(14)) % n).reshape(2000, -1)[:, :n]
    counts = common[indices].sum(axis=1)
    if not counts.all():
        raise ValueError("bootstrap draws with no comparable dates")
    sums = np.stack([np.bincount(i, minlength=n) for i in indices])
    samples = sums @ np.nan_to_num(delta) / counts[:, None]
    lo, hi = np.percentile(samples, [2.5, 97.5], axis=0)
    sites = full[:, common].mean(axis=1)
    comparisons = {}
    for j, name in enumerate(MODELS[1:]):
        diff = sites[:, 0]-sites[:, j+1]
        comparisons[name] = dict(delta_mu=round(float(mean[0]-mean[j+1]), 6),
                                 ci95_mu=[round(float(z[j]), 6) for z in (lo, hi)],
                                 wins=int(sum(diff < 0)), ties=int(sum(diff == 0)),
                                 losses=int(sum(diff > 0)))
    coverage_ok = all(np.isfinite(a).all(axis=1).sum()*100 >= 95*n for a in full)
    return dict(series=len(losses), common_days=int(common.sum()), planned_days=n,
                coverage_ok=coverage_ok,
                mae_mu={k: round(float(v), 6) for k, v in zip(MODELS, mean)},
                gated_minus_control=comparisons), bool(coverage_ok and hi[0] < 0)


def run(directory, trace=None):
    dates, data, source = read(directory)
    frozen = discover(*examples(source))
    if frozen is None:
        raise ValueError("insufficient German reference data")
    sites, matrices = {}, {}
    for k, y in data.items():
        config, events = replay_site(dates, y, frozen)
        if trace is not None:
            for issue, actual in events:
                trace.write(canonical(dict(site=k, issue=issue, observed=actual))+"\n")
        sites[k], matrices[k] = summarize(config, events)
    primary, passed = panel([matrices[k] for k in CFG["primary"]])
    secondary, _ = panel([matrices[k] for k in CFG["secondary"]])
    code = {p: digest(HERE/p) for p in ("learner.py", "archive.py", "replay.py", "requirements.txt")}
    return dict(protocol_sha256=LOCK, code_sha256=code, frozen=frozen.describe(),
                primary_pass=passed, primary=primary, secondary=secondary, sites=sites)


def check(result, expected):
    if canonical(result) != canonical(expected):
        raise ValueError("certificate mismatch")


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("data", type=Path)
    command.add_argument("--fetch", action="store_true")
    command.add_argument("--trace", type=Path)
    mode = command.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--write", type=Path)
    args = command.parse_args()
    if args.fetch:
        fetch(args.data)
    with threadpool_limits(limits=1):
        if args.trace:
            with args.trace.open("x", encoding="utf-8") as trace:
                result = run(args.data, trace)
        else:
            result = run(args.data)
    if args.verify:
        check(result, json.loads((HERE/"certificate.json").read_text()))
        print("Replay verified. Primary pass =", result["primary_pass"])
    else:
        with args.write.open("x", encoding="utf-8") as out:
            json.dump(result, out, sort_keys=True, indent=2, allow_nan=False)
            out.write("\n")
        print("Primary pass =", result["primary_pass"])


if __name__ == "__main__":
    main()
