"""Reproducible offline pilots. Python 3.12, standard library only.

All scores use integer fixed-point records; selection precedes holdout.
This is conventional residual smoothing with an explicit zero-cut and a
retained outcome ledger, not a claim of a new forecasting algorithm.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "manifest.json"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rounded(n, d):
    """Exact nearest integer, ties to even, including negative values."""
    require(d > 0, "nonpositive denominator")
    q, r = divmod(n, d)
    return q + int(2*r > d or (2*r == d and q % 2 == 1))


def encode(raw, scale):
    if raw is None or raw.strip().upper() in {"", "NA", "NAN", "NULL"}:
        return None
    try:
        number = Decimal(raw)
    except InvalidOperation as err:
        raise ValueError("invalid measurement") from err
    require(number.is_finite(), "nonfinite measurement")
    num, den = number.as_integer_ratio()
    return rounded(num * scale, den)


def bounded(x, spec, scale):
    if "lower_bound" in spec:
        x = max(x, spec["lower_bound"] * scale)
    if "upper_bound" in spec:
        x = min(x, spec["upper_bound"] * scale)
    return x


def parse_date(row, ident):
    if ident == "pm25":
        dt = datetime(*(int(row[k]) for k in ("year", "month", "day", "hour")))
        return dt.isoformat(timespec="hours")
    if ident == "water":
        return datetime.strptime(row["Date"], "%d/%m/%Y").date().isoformat()
    return datetime.strptime(row["DATE" if ident == "vix" else "date"], "%Y-%m-%d").date().isoformat()


def read_archive(directory, spec, scale):
    path = directory / spec["filename"]
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == spec["sha256"], "source hash mismatch: " + spec["id"])
    if spec["id"] == "wheat":
        archive = json.loads(raw, parse_float=Decimal)
        require(archive["units"]["production"] == "(1000 MT)", "unexpected production unit")
        years = archive["years"]
        require(years == list(range(years[0], years[-1]+1)), "noncontiguous annual archive")
        taken = [i for i, year in enumerate(years)
                 if f"{year}-01-01" < spec["end_exclusive"]]
        require(all(years[i] < archive["year_provisional"] and
                    years[i] < archive["year_projection"] for i in taken), "provisional crop year")
        values = []
        for key in spec["series"]:
            v = archive["series"][key]["production"]
            require(len(v) == len(years), "production length mismatch")
            selected = [None if v[i] is None else encode(str(v[i]), scale) for i in taken]
            require(all(x is None or x >= 0 for x in selected), "negative production")
            values.append(selected)
        return [f"{years[i]}-01-01" for i in taken], values
    rows = {}
    previous = ""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            t = parse_date(row, spec["id"])
            require(t > previous, "duplicate or nonchronological source row")
            previous = t
            if t >= spec["end_exclusive"]:
                continue
            vals = [encode(row[key], scale) for key in spec["series"]]
            if spec["metric"] == "Brier":
                vals = [None if v is None else scale * int(v >= spec["event_threshold_mm"] * scale) for v in vals]
            for v in vals:
                require(v is None or v == bounded(v, spec, scale), "observation outside declared domain")
            rows[t] = vals
    require(bool(rows), "empty source")
    times = list(rows)
    # Missing calendar timestamps are explicit missing records. Trading-day
    # rows are an observed-session index, not a calendar-day forecast.
    if spec["cadence"] != "trading row":
        hourly = spec["cadence"] == "hour"
        dt = datetime.fromisoformat(times[0])
        end = datetime.fromisoformat(times[-1])
        step = timedelta(hours=1) if hourly else timedelta(days=1)
        times = []
        while dt <= end:
            times.append(dt.isoformat(timespec="hours") if hourly else dt.date().isoformat())
            dt += step
    return times, [[rows.get(t, [None]*len(spec["series"]))[j] for t in times] for j in range(len(spec["series"]))]


def causal_forecasts(y, spec, scale, alphas):
    """Each output at target t uses values only through t-h (inclusive).

    The state is the quantized EWMA of matured persistence residuals.
    Zero alpha specializes identically to persistence.
    """
    h = spec["horizon"]
    require(h >= 1, "invalid forecast horizon")
    states = dict.fromkeys(alphas, 0)
    levels = {20: None, 50: None}
    names = ["persistence", "mean3", "mean7", "drift", "ewma20", "ewma50"]
    names += ["cut_" + str(a) for a in alphas]
    for origin, current in enumerate(y):
        if current is not None:
            for a, old in levels.items():
                levels[a] = current if old is None else rounded((100-a)*old+a*current, 100)
            if origin >= h and y[origin-h] is not None:
                residual = current - y[origin-h]
                for a, state in states.items():
                    states[a] = rounded((100-a)*state+a*residual, 100)
        if current is None:
            yield origin+h, dict.fromkeys(names)
            continue
        predictions = {"persistence": current}
        for count in (3, 7):
            recent = [v for v in y[max(0, origin-count+1):origin+1] if v is not None]
            predictions["mean"+str(count)] = rounded(sum(recent), len(recent))
        prior = y[origin-h] if origin >= h else None
        predictions["drift"] = current if prior is None else 2*current-prior
        predictions.update(("ewma"+str(a), value) for a, value in levels.items())
        predictions.update(("cut_"+str(a), current+state) for a, state in states.items())
        yield origin+h, {k: bounded(v, spec, scale) for k, v in predictions.items()}


def score(y, times, spec, conf):
    scale = conf["scale"]
    alphas = conf["correction_alpha_percent"]
    models = conf["baseline_order"] + ["cut_"+str(a) for a in alphas]
    phases = ["development", "holdout"]
    stats = {p: {"planned": 0, "paired": 0, "missing_outcome": 0, "missing_origin": 0,
                 "loss_numerator": dict.fromkeys(models, 0)} for p in phases}
    hashes = {p: hashlib.sha256() for p in phases}
    h = spec["horizon"]
    forecast_rows = dict(causal_forecasts(y, spec, scale, alphas))
    for i, t in enumerate(times):
        if t < spec["development_start"]:
            continue
        phase = "holdout" if t >= spec["holdout_start"] else "development"
        st = stats[phase]
        st["planned"] += 1
        actual = y[i]
        preds = forecast_rows.get(i, dict.fromkeys(models))
        require(preds["cut_0"] == preds["persistence"], "zero specialization violated")
        if actual is None:
            st["missing_outcome"] += 1
        elif i < h or preds["persistence"] is None:
            st["missing_origin"] += 1
        else:
            st["paired"] += 1
            for model in models:
                err = abs(actual - preds[model])
                st["loss_numerator"][model] += err**2 if spec["metric"] == "Brier" else err
        hashes[phase].update(canonical([t, times[i-h] if i >= h else None, actual, preds]) + b"\n")
    dev = stats["development"]
    require(dev["paired"] > 0 and stats["holdout"]["paired"] > 0, "empty comparison cohort")
    best_baseline = min(conf["baseline_order"], key=lambda k: dev["loss_numerator"][k])
    # Deterministic tie order prefers the exact zero specialization.
    best_candidate = min(("cut_"+str(a) for a in alphas), key=lambda k: dev["loss_numerator"][k])
    for p, st in stats.items():
        require(st["planned"] == st["paired"]+st["missing_origin"]+st["missing_outcome"], "coverage reconciliation")
        st["loss_denominator"] = st["paired"] * scale**(2 if spec["metric"] == "Brier" else 1)
        st["record_sha256"] = hashes[p].hexdigest()
    return {"selected_baseline": best_baseline, "selected_candidate": best_candidate, **stats}


def run(directory, manifest=MANIFEST):
    conf = json.loads(manifest.read_text())
    require(conf["scale"] == 1000 and conf["correction_alpha_percent"][0] == 0, "unsupported protocol")
    out = {"schema": "global-challenge-retrospective-v1", "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
           "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "datasets": []}
    for spec in conf["datasets"]:
        times, series = read_archive(directory, spec, conf["scale"])
        measurements = {name: score(y, times, spec, conf) for name, y in zip(spec["series"], series, strict=True)}
        out["datasets"].append({"id": spec["id"], "application": spec["application"], "source_sha256": spec["sha256"],
                                "metric": spec["metric"], "unit": spec["unit"], "scope": spec["scope"],
                                "first": times[0], "last": times[-1], "timeline_rows": len(times),
                                "series": measurements})
    out["certificate_sha256"] = digest(out)
    return out


def verify(directory, certificate):
    expected = json.loads(certificate.read_text())
    actual = run(directory)
    require(expected == actual, "certificate replay mismatch")
    return actual["certificate_sha256"]


def shadow(directory, certificate, dataset, series):
    """Offline next-target estimate, source-pinned and independently replayed.

    It emits an uncommitted estimate only. Production observations, timing,
    permissions and acceptance must be provided through Recognition Operations.
    """
    verify(directory, certificate)
    conf = json.loads(MANIFEST.read_text())
    cert = json.loads(certificate.read_text())
    spec = next(s for s in conf["datasets"] if s["id"] == dataset)
    record = next(s for s in cert["datasets"] if s["id"] == dataset)
    times, values = read_archive(directory, spec, conf["scale"])
    data = values[spec["series"].index(series)]
    _, forecasts = list(causal_forecasts(data, spec, conf["scale"], conf["correction_alpha_percent"]))[-1]
    entry = record["series"][series]
    return {"mode": "archived-shadow-only", "application": spec["application"], "series": series,
            "origin": times[-1], "horizon_rows": spec["horizon"], "cadence": spec["cadence"],
            "scale": conf["scale"], "unit": spec["unit"], "source_sha256": spec["sha256"],
            "certificate_sha256": cert["certificate_sha256"],
            "baseline": forecasts[entry["selected_baseline"]], "candidate": forecasts[entry["selected_candidate"]],
            "baseline_model": entry["selected_baseline"], "candidate_model": entry["selected_candidate"],
            "committed": False}


def export_rows(directory, certificate, dataset, series, output):
    """Export every planned archived holdout target, including omissions.

    Archive labels are not authenticated issue times. This file cannot be
    imported as field/prospective evidence without independent site records.
    """
    verify(directory, certificate)
    conf = json.loads(MANIFEST.read_text())
    cert = json.loads(certificate.read_text())
    spec = next(s for s in conf["datasets"] if s["id"] == dataset)
    record = next(s for s in cert["datasets"] if s["id"] == dataset)
    times, values = read_archive(directory, spec, conf["scale"])
    data = values[spec["series"].index(series)]
    entry = record["series"][series]
    forecasts = dict(causal_forecasts(data, spec, conf["scale"], conf["correction_alpha_percent"]))
    h = spec["horizon"]
    with output.open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["mode", "application", "series", "target_label", "origin_label",
                         "status", "scale", "unit", "observation", "persistence",
                         "baseline", "candidate", "baseline_model", "candidate_model",
                         "source_sha256", "certificate_sha256"])
        for i, t in enumerate(times):
            if t < spec["holdout_start"]:
                continue
            pred = forecasts.get(i, {})
            status = ("missing_outcome" if data[i] is None else
                      "missing_origin" if pred.get("persistence") is None else "paired")
            writer.writerow(["archive_not_field", spec["application"], series, t,
                             times[i-h] if i >= h else "", status, conf["scale"], spec["unit"],
                             data[i], pred.get("persistence"), pred.get(entry["selected_baseline"]),
                             pred.get(entry["selected_candidate"]), entry["selected_baseline"],
                             entry["selected_candidate"], spec["sha256"], cert["certificate_sha256"]])
    return entry["holdout"]["planned"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["bench", "verify", "shadow", "export"])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--certificate", type=Path, default=HERE/"certificate.json")
    parser.add_argument("--dataset")
    parser.add_argument("--series")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "bench":
            result = run(args.data)
            # A failed run never silently overwrites the reference certificate.
            with args.certificate.open("x", encoding="utf-8") as f:
                f.write(json.dumps(result, indent=2, sort_keys=True)+"\n")
            print(result["certificate_sha256"])
        elif args.command == "verify":
            print("PASS", verify(args.data, args.certificate))
        else:
            require(args.dataset and args.series, "--dataset and --series required")
            if args.command == "shadow":
                print(json.dumps(shadow(args.data, args.certificate, args.dataset, args.series), indent=2))
            else:
                require(args.output is not None, "--output required")
                print("EXPORTED", export_rows(args.data, args.certificate, args.dataset, args.series, args.output))
    except (ValueError, OSError, KeyError, StopIteration, IndexError) as e:
        parser.exit(2, f"FAIL: {e}\n")


if __name__ == "__main__":
    main()
