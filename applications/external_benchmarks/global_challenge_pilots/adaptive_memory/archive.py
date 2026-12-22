"""Pinned inputs, fixed cohorts, and the original contextual eleven-expert control."""
import csv
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
LOCK = "d758d696a735eb8716064ff833aeaa87db56a5d2f1c20ff70242e3103e7ca48c"


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError("digest mismatch: " + path.name)


def protocol():
    verify(HERE/"protocol.json", LOCK)
    cfg = json.loads((HERE/"protocol.json").read_text())
    for name, pin in cfg["legacy_sha256"].items():
        verify(HERE.parent/name, pin)
    return cfg


CFG = protocol()
sys.path.insert(0, str(HERE.parent))
import benchmark
import memory_learning as memory
import self_learning as learning


def fetch(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, spec in CFG["inputs"].items():
        path = directory/name
        if not path.exists():
            with urlopen(spec["url"], timeout=90) as stream:
                body = stream.read()
            if sha256(body).hexdigest() != spec["sha256"]:
                raise ValueError("source bytes changed: "+name)
            with path.open("xb") as target:
                target.write(body)
        verify(path, spec["sha256"])


def calendar(start, stop):
    first, end = map(date.fromisoformat, (start, stop))
    return [(first+timedelta(days=i)).isoformat() for i in range((end-first).days)]


def rows(directory, name):
    path = directory/name
    verify(path, CFG["inputs"][name]["sha256"])
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def add(series, day, raw):
    if date.fromisoformat(day).isoformat() != day or day in series:
        raise ValueError("duplicate or invalid day "+day)
    level = benchmark.encode(raw, 1000)
    if level is not None and level < 0:
        raise ValueError("negative energy")
    series[day] = level


def read(directory):
    dates = calendar(CFG["history_start"], CFG["test_stop_exclusive"])
    data = {site: {} for site in CFG["primary"]+CFG["secondary"]}
    for row in rows(directory, "study1_daily.csv"):
        day = row["date"]
        if dates[0] <= day <= dates[-1]:
            for site in CFG["primary"]:
                add(data[site], day, row["energy_met_"+site+"_mu"])
    for row in rows(directory, "study3_states.csv"):
        site, day = row["state"], row["date"]
        if site in CFG["secondary"] and dates[0] <= day <= dates[-1]:
            add(data[site], day, row["energy_met_mu"])
    german = {}
    stop = CFG["source_stop_exclusive"]
    source_dates = calendar("2011-01-01", stop)
    for row in rows(directory, "germany.csv"):
        if source_dates[0] <= row["Date"] < stop:
            add(german, row["Date"], row["Consumption"])
    if any(not s for s in data.values()) or len(german) != len(source_dates):
        raise ValueError("unexpected source or missing site")
    return (dates, {k: [v.get(t) for t in dates] for k, v in data.items()},
            [german[t] for t in source_dates])


def legacy_forecasts(dates, values, start):
    """Select before the first shadow day. Mask the current label at issue."""
    settings = dict(metric="MAE", development_start=CFG["development_start"],
                    holdout_start=dates[start])
    _, records, _, spec = memory.banks(dates, values, settings)
    grid = dict(context_modes=["trend", "phase", "joint"],
                loss_ewma_alpha_percent=[2, 10, 30], ensemble_sizes=[1, 3],
                context_prior_count=16)
    config = memory.select(records[:start], spec, grid)["configuration"]
    model = learning.Learner(*config, grid["context_prior_count"])
    issued = {}
    for i, row in enumerate(records):
        learning.mature(model, records, i, 1, "MAE")
        if row.target >= start:
            issued[row.target] = model.predict(row._replace(observed=None))
    return config, issued
