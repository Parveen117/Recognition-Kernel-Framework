"""Compare two frozen methods on disjoint-date India and external ONS Brazil panels."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from threadpoolctl import threadpool_limits

from archive import CFG, HERE, add, calendar, digest, learning, memory, rows, verify
from diagnose import WithoutWeekly
from learner import BLOCK, Trial, discover, examples
from repair import Repair
from replay import canonical, check

PIN = "be33c16e08b7f850b3362f9fd4eac6bdcba676965a9f5cf4d0964a0a3fc36949"
verify(HERE/"validation.json", PIN)
PLAN = json.loads((HERE/"validation.json").read_text())
MODELS = ["v2"]+PLAN["comparators"]


def fetch_inputs(directory):
    directory.mkdir(exist_ok=True, parents=True)
    br = PLAN["panels"]["brazil"]
    sources = {k: (br["base"]+k, v) for k, v in br["files"].items()}
    for name in ("germany.csv", "study1_daily.csv"):
        item = CFG["inputs"][name]
        sources[name] = item["url"], item["sha256"]
    for name, (url, pin) in sources.items():
        dest = directory/name
        if not dest.exists():
            with urlopen(url, timeout=90) as f:
                body = f.read()
            if sha256(body).hexdigest() != pin:
                raise ValueError("changed source " + name)
            with dest.open("xb") as f:
                f.write(body)
        verify(dest, pin)


def load_panel(directory, name, plan):
    days = calendar(plan["history"], plan["stop"])
    tables = {k: {} for k in plan["sites"]}
    if name == "india":
        for row in rows(directory, "study1_daily.csv"):
            if days[0] <= row["date"] <= days[-1]:
                for k, readings in tables.items():
                    add(readings, row["date"], row["energy_met_"+k+"_mu"])
    elif name == "brazil":
        for filename, pin in plan["files"].items():
            verify(directory/filename, pin)
            with (directory/filename).open(encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    day = row["din_instante"]
                    if days[0] <= day <= days[-1]:
                        add(tables[row["id_subsistema"]], day, row["val_cargaenergiamwmed"])
    else:
        raise ValueError("panel not enrolled")
    if not all(tables.values()):
        raise ValueError("site absent")
    return days, {k: [table.get(day) for day in days] for k, table in tables.items()}


def contextual(dates, y, start, dev):
    # Same grid as v1, reselected on this panel's lead-in only.
    settings = dict(metric="MAE", development_start=dev, holdout_start=dates[start])
    _, records, _, spec = memory.banks(dates, y, settings)
    grid = dict(context_modes=["trend", "phase", "joint"],
                loss_ewma_alpha_percent=[2, 10, 30], ensemble_sizes=[1, 3],
                context_prior_count=16)
    config = memory.select(records[:start], spec, grid)["configuration"]
    model = learning.Learner(*config, 16)
    forecasts = {}
    for i, row in enumerate(records):
        learning.mature(model, records, i, 1, "MAE")
        if row.target >= start:
            forecasts[row.target] = model.predict(row._replace(observed=None))
    return list(config), forecasts


def simulate(dates, y, spec, frozen):
    first = dates.index(spec["first"])
    start = first-BLOCK
    config, legacy = contextual(dates, y, start, spec["development"])
    v1, stripped, v2 = Trial(frozen), WithoutWeekly(), Repair()
    events = []
    for t in range(start, len(dates)):
        past = y[:t]
        old, status, review = v1.issue(past, legacy[t])
        no_weekly = stripped.issue(past, v1, old, review)
        new, meta = v2.issue(past)
        if (old is None) != (new is None):
            raise ValueError("mismatched availability")
        if new is not None:
            new.update(v1=old["gated"], no_weekly=no_weekly)
            for k in MODELS:
                if k not in new:
                    new[k] = old[k]
            if not all(type(x) is int and x >= 0 for x in new.values()):
                raise ValueError("invalid issue")
        issue = dict(day=dates[t], test=t >= first, v1_status=status,
                     v1_review=review, repair=meta, predictions=new)
        actual = y[t]
        events.append((issue, actual))
        v1.settle(actual)
        stripped.settle(actual)
        v2.settle(actual)
    return config, events


def report(config, events):
    issues, labels = sha256(), sha256()
    uses, levels, old = Counter(), Counter(), Counter()
    matrix, no_truth, no_issue = [], 0, 0
    for item, y in events:
        issues.update((canonical(item)+"\n").encode())
        labels.update((canonical([item["day"], y])+"\n").encode())
        if not item["test"]:
            continue
        mode, pred = item["repair"], item["predictions"]
        old[item["v1_status"]] += 1
        uses[mode["status"]] += 1
        no_issue += pred is None
        no_truth += y is None
        if pred is not None:
            a = mode["gain"]
            levels["zero" if a == 0 else "full" if a == 1 else "partial"] += 1
        if pred is None or y is None:
            matrix.append([np.nan]*len(MODELS))
        else:
            matrix.append([abs(pred[m]-y) for m in MODELS])
    full = np.asarray(matrix, dtype=float)
    pairs = full[np.isfinite(full).all(axis=1)]
    if not len(pairs):
        raise ValueError("empty site")
    total = dict(zip(MODELS, pairs.sum(axis=0).astype(int).tolist(), strict=True))
    return dict(planned=len(full), issued=len(full)-no_issue, missing_truth=no_truth,
                paired=len(pairs), repair_status=dict(uses), v1_status=dict(old),
                fractions=dict(levels), legacy_config=config,
                issue_sha256=issues.hexdigest(), truth_sha256=labels.hexdigest(),
                total_abs_thousandths=total,
                mae={m: round(v/len(pairs)/1000, 6) for m, v in total.items()}), full


def panel(matrices):
    full = np.stack(matrices)
    paired = np.isfinite(full).all(axis=2)
    common = paired.all(axis=0)
    n = len(common)
    if not common.any():
        raise ValueError("empty common panel")
    daily = full.mean(axis=0)/1000
    mean = daily[common].mean(axis=0)
    delta = daily[:, :1]-daily[:, 1:]
    rng = np.random.default_rng(20261222)
    starts = rng.integers(n, size=(2000, (n+13)//14))
    indices = ((starts[:, :, None]+np.arange(14)) % n).reshape(2000, -1)[:, :n]
    counts = common[indices].sum(axis=1)
    if not counts.all():
        raise ValueError("empty bootstrap replicate")
    sums = np.stack([np.bincount(i, minlength=n) for i in indices])
    samples = sums @ np.nan_to_num(delta) / counts[:, None]
    lo, hi = np.percentile(samples, [2.5, 97.5], axis=0)
    differences = {k: dict(delta=round(float(mean[0]-mean[j+1]), 6),
                           ci95=[round(float(z[j]), 6) for z in (lo, hi)])
                   for j, k in enumerate(MODELS[1:])}
    coverage = bool((paired.sum(axis=1)*100 >= 95*n).all())
    passed = coverage and all(hi[MODELS.index(k)-1] < 0 for k in ("v1", "ridge"))
    return dict(planned_days=n, common_days=int(common.sum()), coverage_ok=coverage,
                passed=bool(passed), mae={k: round(float(v), 6) for k, v in zip(MODELS, mean)},
                v2_minus_control=differences)


def run(directory, trace=None):
    first = HERE/"certificate.json"
    verify(first, PLAN["first_certificate_sha256"])
    v1 = json.loads(first.read_text())
    for name, pin in v1["code_sha256"].items():
        verify(HERE/name, pin)
    germany = {}
    for row in rows(directory, "germany.csv"):
        if "2011-01-01" <= row["Date"] < CFG["source_stop_exclusive"]:
            add(germany, row["Date"], row["Consumption"])
    frozen = discover(*examples([germany[t] for t in sorted(germany)]))
    check(frozen.describe(), v1["frozen"])
    result = {}
    for name, spec in PLAN["panels"].items():
        dates, series = load_panel(directory, name, spec)
        scores, matrices = {}, []
        for site, y in series.items():
            config, events = simulate(dates, y, spec, frozen)
            if trace is not None:
                for issue, actual in events:
                    trace.write(canonical(dict(panel=name, site=site, issue=issue, truth=actual))+"\n")
            scores[site], m = report(config, events)
            matrices.append(m)
        result[name] = dict(unit=spec["unit"], sites=scores, aggregate=panel(matrices))
    return dict(protocol_sha256=PIN, scripts={k: digest(HERE/k) for k in
                ("compare.py", "repair.py", "diagnose.py", "protocol.json")},
                passed=all(v["aggregate"]["passed"] for v in result.values()), panels=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--trace", type=Path)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    if args.fetch:
        fetch_inputs(args.data)
    with threadpool_limits(limits=1):
        if args.trace:
            with args.trace.open("x", encoding="utf-8") as trace:
                result = run(args.data, trace)
        else:
            result = run(args.data)
    if args.write:
        with args.write.open("x") as out:
            json.dump(result, out, sort_keys=True, indent=2, allow_nan=False)
            out.write("\n")
    else:
        check(result, json.loads((HERE/"validation_certificate.json").read_text()))
        print("Replay verified.")
    print("Both panels passed =", result["passed"])
