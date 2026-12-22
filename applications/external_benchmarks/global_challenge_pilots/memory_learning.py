"""Complementary history as optional experts for the existing contextual learner.

Python 3.12, stdlib. Inputs are historical archives, forecasts are simulated
one calendar day ahead. No service, hardware or decision authority.
"""
import argparse
import csv
import hashlib
import itertools
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import median

import benchmark as base
import discovery_memory as discovery
import self_learning as learning

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "memory_protocol.json"
SCALE = 1000


def daily(path, site):
    base.require(learning.sha(path) == site["sha256"], "archive pin mismatch")
    readings = {}
    slots = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if site["id"] == "pjm":
                stamp = datetime.fromisoformat(row["Datetime"])
                base.require(stamp.minute == stamp.second == stamp.microsecond == 0, "off hour")
                slots[stamp.date()].append((stamp.hour, base.encode(row["PJM_Load_MW"], SCALE)))
                continue
            if site["id"] == "new_york" and row["location"] != "New York":
                continue
            key, val = ("Date", "Consumption") if site["id"] == "germany" else ("date", "precipitation")
            day = date.fromisoformat(row[key])
            base.require(day not in readings, "duplicate date")
            readings[day] = base.encode(row[val], SCALE)
    for day, pairs in slots.items():
        if (len(pairs) == 24 and len({h for h, _ in pairs}) == 24
                and all(v is not None and v >= 0 for _, v in pairs)):
            readings[day] = base.rounded(sum(v for _, v in pairs), 24)
    first, stop = (date.fromisoformat(site[k]) for k in ("start", "end_exclusive"))
    calendar = [first + timedelta(days=i) for i in range((stop-first).days)]
    raw = [readings.get(d) for d in calendar]
    base.require(all(v is None or v >= 0 for v in raw), "negative measurement")
    return [d.isoformat() for d in calendar], raw


def rain_channels(raw):
    """Hierarchical order-1/2/3 estimates, updated after observing the origin."""
    stats = defaultdict(lambda: [0, 0])
    history = ()
    events = count = 0
    for value in raw:
        if value is None:
            history = ()
            yield (None,)*3
            continue
        hit = discovery.event(value)
        for k in range(1, len(history)+1):
            discovery.counts_add(stats, history[:k], hit)
        count += 1
        events += hit
        history = (discovery.rain_bin(value),) + history[:2]
        p = Fraction(events+1, count+2)
        out = []
        for k in (1, 2, 3):
            if k <= len(history):
                p = discovery.rate(stats[history[:k]], p)
            out.append(round(SCALE*p))
        yield tuple(out)


def demand_channels(raw):
    """Carry the signed weekly change, plus a half correction and a robust control."""
    for i, y in enumerate(raw):
        if y is None:
            yield (None,)*3
            continue
        anchor = raw[i-6] if i >= 6 and raw[i-6] is not None else y
        delta = y-raw[i-7] if i >= 7 and raw[i-7] is not None else 0
        prior = [raw[i-k]-raw[i-k-7] for k in range(3)
                 if i >= k+7 and raw[i-k] is not None and raw[i-k-7] is not None]
        robust = median(prior) if len(prior) == 3 else delta
        yield tuple(max(0, anchor + v) for v in (delta, base.rounded(delta, 2), robust))


def banks(times, raw, site):
    rain = site["metric"] == "Brier"
    spec = dict(site, horizon=1, cadence="day", lower_bound=0)
    if rain:
        spec["upper_bound"] = 1
    truth = [v if v is None or not rain else SCALE*discovery.event(v) for v in raw]
    old = learning.records(times, truth, spec)
    channels = rain_channels(raw) if rain else demand_channels(raw)
    extended = [row._replace(forecasts=row.forecasts+extra)
                for row, extra in zip(old, channels)]
    base.require(len(extended) == len(old), "channel horizon")
    labels = ("rain_order1", "rain_order2", "rain_order3") if rain else (
        "weekly_change", "half_change", "median_change")
    return old, extended, learning.EXPERTS + labels, spec


def select(rows, spec, cfg):
    """Same search and tie order as the original, generalized to variable width."""
    cuts = list(itertools.product(cfg["context_modes"], cfg["loss_ewma_alpha_percent"],
                                  cfg["ensemble_sizes"]))
    models = [learning.Learner(*c, cfg["context_prior_count"]) for c in cuts]
    sums = [0]*len(cuts)
    static = [0]*len(rows[0].forecasts)
    first = next(i for i, r in enumerate(rows) if r.phase == "holdout")
    n = 0
    for i, row in enumerate(rows[:first]):
        for m in models:
            learning.mature(m, rows, i, 1, spec["metric"])
        if (row.phase != "development" or row.target >= first
                or row.observed is None or row.forecasts[0] is None):
            continue
        for j, m in enumerate(models):
            sums[j] += learning.loss(m.predict(row), row.observed, spec["metric"])
        for j, v in enumerate(row.forecasts):
            static[j] += learning.loss(v, row.observed, spec["metric"])
        n += 1
    base.require(n > 0, "empty development")
    best = min(range(len(cuts)), key=sums.__getitem__)
    return dict(configuration=cuts[best], paired=n, loss=sums[best],
                static_index=min(range(len(static)), key=static.__getitem__),
                static_losses=static, configuration_losses=sums)


class MatchedEWMA:
    """Conventional conditional EWMA ranking, independently maintained per expert."""
    def __init__(self, config, prior, width):
        self.mode, self.alpha, self.size = config
        self.width = width
        self.prior = prior
        self.states = {}
        self.seen = defaultdict(int)

    def key(self, row):
        return row.context[("trend", "phase", "joint").index(self.mode)]

    def update(self, row, metric):
        if row.observed is None or row.forecasts[0] is None:
            return
        for c in (None, self.key(row)):
            self.seen[c] += 1
            for j, f in enumerate(row.forecasts):
                diff = abs(f-row.observed)
                error = diff*diff if metric == "Brier" else diff
                prior = self.states.get((c, j), error)
                self.states[c, j] = round(Fraction((100-self.alpha)*prior+self.alpha*error, 100))

    def predict(self, row):
        if row.forecasts[0] is None or not self.seen[None]:
            return row.forecasts[0]
        key = self.key(row)
        n = self.seen[key]
        def score(j):
            g = self.states[None, j]
            local = self.states.get((key, j), g)
            return round(Fraction(g*self.prior+n*local, n+self.prior))
        order = sorted(range(self.width), key=score)[:self.size]
        weights = [1 << k for k in reversed(range(self.size))]
        return round(Fraction(sum(w*row.forecasts[j] for w, j in zip(weights, order, strict=True)),
                              sum(weights)))


def rain_diagnostics(raw, old, extra, spec, cfg):
    """Separate the gains from the additional categories and longer histories."""
    binary = [None if v is None else discovery.event(v)*10*SCALE for v in raw]
    same_information = [r._replace(forecasts=r.forecasts+new)
                        for r, new in zip(old, rain_channels(binary))]
    one_day = [r._replace(forecasts=r.forecasts[:-2]) for r in extra]
    summary = {}
    for name, rows in (("binary_history", same_information), ("one_category_day", one_day)):
        choice = select(rows, spec, cfg)
        model = learning.Learner(*choice["configuration"], cfg["context_prior_count"])
        total = n = 0
        for i, row in enumerate(rows):
            learning.mature(model, rows, i, 1, spec["metric"])
            if row.phase == "holdout" and row.observed is not None and row.forecasts[0] is not None:
                total += learning.loss(model.predict(row), row.observed, spec["metric"])
                n += 1
        summary[name] = dict(configuration=choice["configuration"],
                             development_loss=choice["loss"], paired=n, numerator=total)
    return summary


def evaluate(times, raw, site, cfg):
    old, extra, labels, spec = banks(times, raw, site)
    before, after = select(old, spec, cfg), select(extra, spec, cfg)
    base.require(before["paired"] == after["paired"], "development cohorts differ")
    switch = after["loss"] < before["loss"]
    metric, prior = spec["metric"], cfg["context_prior_count"]
    baseline = learning.Learner(*before["configuration"], prior)
    extended = learning.Learner(*after["configuration"], prior)
    # Cross the two development-selected configurations with both banks.
    fixed_config = learning.Learner(*before["configuration"], prior)
    changed_config = learning.Learner(*after["configuration"], prior)
    matched = MatchedEWMA(after["configuration"], prior, len(labels))
    loss = defaultdict(int)
    hash_rows = hashlib.sha256()
    counts = dict(planned=0, paired=0, missing_origin=0, missing_target=0)
    changes = 0
    for i, (row, aug) in enumerate(zip(old, extra, strict=True)):
        learning.mature(baseline, old, i, 1, metric)
        learning.mature(extended, extra, i, 1, metric)
        learning.mature(fixed_config, extra, i, 1, metric)
        learning.mature(changed_config, old, i, 1, metric)
        if i:
            matched.update(extra[i-1], metric)
        if row.phase != "holdout":
            continue
        counts["planned"] += 1
        base.require(extended.predict(aug, 0) == row.forecasts[0], "zero specialization")
        b, a = baseline.predict(row), extended.predict(aug)
        conv = matched.predict(aug)
        base.require(conv == a, "conventional disagreement")
        preds = dict(original=b, expanded=a, matched=conv,
                     expanded_old_config=fixed_config.predict(aug),
                     original_new_config=changed_config.predict(row),
                     development_choice=a if switch else b,
                     persistence=row.forecasts[0], best_static=aug.forecasts[after["static_index"]])
        preds.update(zip(labels[-3:], aug.forecasts[-3:], strict=True))
        if row.observed is None:
            counts["missing_target"] += 1
        elif row.forecasts[0] is None:
            counts["missing_origin"] += 1
        else:
            counts["paired"] += 1
            changes += a != b
            for name, value in preds.items():
                loss[name] += learning.loss(value, row.observed, metric)
        hash_rows.update(base.canonical([times[row.origin], times[row.target], row.observed,
                                         aug.forecasts, preds])+b"\n")
    n = counts["paired"]
    base.require(n and n+counts["missing_origin"]+counts["missing_target"] == counts["planned"],
                 "cohort mismatch")
    diagnostics = rain_diagnostics(raw, old, extra, spec, cfg) if metric == "Brier" else {}
    base.require(all(d["paired"] == n for d in diagnostics.values()), "diagnostic coverage")
    return dict(rain_ablations=diagnostics, dataset=site["id"], metric=metric, unit=site["unit"], experts=labels,
                original_selection=before, expanded_selection=after,
                development_choice="expanded" if switch else "original",
                holdout=counts, changed_predictions=changes, numerators=dict(loss),
                denominator=n*(SCALE**2 if metric == "Brier" else SCALE),
                records_sha256=hash_rows.hexdigest(), updates=extended.updates,
                final_state_sha256=base.digest(extended.state()))


def run(directory):
    protocol = json.loads(PROTOCOL.read_text())
    for name, pin in protocol["sources"].items():
        base.require(learning.sha(HERE/name) == pin, "dependency mismatch "+name)
    cfg = json.loads(learning.PROTOCOL.read_text())
    results = [evaluate(*daily(directory/s["file"], s), s, cfg) for s in protocol["sites"]]
    packet = dict(schema=protocol["schema"], protocol_sha256=learning.sha(PROTOCOL),
                  runner_sha256=learning.sha(Path(__file__)), results=results)
    return json.loads(base.canonical(packet))


def verify(data, certificate):
    base.require(base.canonical(run(data)) == base.canonical(json.loads(certificate.read_text())),
                 "certificate mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "bench"))
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--certificate", type=Path, default=HERE/"memory_learning_certificate.json")
    args = parser.parse_args()
    if args.command == "verify":
        verify(args.data, args.certificate)
        print("PASS", learning.sha(args.certificate))
    else:
        packet = run(args.data)
        with args.certificate.open("x", encoding="utf-8") as out:
            out.write(json.dumps(packet, sort_keys=True, indent=2)+"\n")
