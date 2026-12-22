"""Recount paired losses and check individual trace hashes without the forecasting code."""
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys


def update(digest, item):
    digest.update((json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode())


def require(test, key):
    if not test:
        raise ValueError("audit mismatch: "+str(key))


def audit(path):
    here = Path(__file__).resolve().parent
    plan = json.loads((here/"validation.json").read_text())
    results = json.loads((here/"validation_certificate.json").read_text())
    require(sha256((here/"validation.json").read_bytes()).hexdigest() == results["protocol_sha256"], "plan")
    sites = defaultdict(list)
    with path.open(encoding="utf-8") as trace:
        for line in trace:
            row = json.loads(line)
            sites[row["panel"], row["site"]].append((row["issue"], row["truth"]))
    models = ["v2"]+plan["comparators"]
    total_pairs = 0
    for name, spec in plan["panels"].items():
        panel = results["panels"][name]
        first = date.fromisoformat(spec["first"])
        start, stop = first-timedelta(days=28), date.fromisoformat(spec["stop"])
        common = defaultdict(list)
        for site in spec["sites"]:
            entries = sites.pop((name, site))
            require(len(entries) == (stop-start).days, site)
            issues, truths = sha256(), sha256()
            paired, complete = [], []
            for i, (item, y) in enumerate(entries):
                day = start+timedelta(days=i)
                require(item["day"] == day.isoformat() and item["test"] == (day >= first), site)
                update(issues, item)
                update(truths, [item["day"], y])
                f = item["predictions"]
                if day >= first and y is not None and f is not None:
                    require(set(f) == set(models), site)
                    losses = {k: abs(f[k]-y) for k in models}
                    paired.append(losses)
                    common[day].append(losses)
                    if item["v1_status"] == "issued" and item["repair"]["status"] == "full":
                        complete.append(losses)
            stored = panel["sites"][site]
            require(issues.hexdigest() == stored["issue_sha256"], site+" issues")
            require(truths.hexdigest() == stored["truth_sha256"], site+" labels")
            require(len(paired) == stored["paired"], site+" count")
            totals = {m: sum(x[m] for x in paired) for m in models}
            require(totals == stored["total_abs_thousandths"], site+" losses")
            total_pairs += len(paired)
            controls = ("v1", "ridge", "phase_ridge", "v2")
            print(name, site, "paired", len(paired), "full inputs", len(complete),
                  {m: round(sum(x[m] for x in complete)/len(complete)/1000, 6) for m in controls})
        dates = [v for v in common.values() if len(v) == len(spec["sites"])]
        require(len(dates) == panel["aggregate"]["common_days"], name)
        for m in models:
            total = sum(x[m] for v in dates for x in v)
            mean = total/(len(dates)*len(spec["sites"]))/1000
            require(round(mean, 6) == panel["aggregate"]["mae"][m], name+" "+m)
    require(not sites, "extra sites")
    print("Verified", total_pairs, "paired site-days for", len(models), "methods")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
