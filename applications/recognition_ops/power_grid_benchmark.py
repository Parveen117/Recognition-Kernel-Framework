"""Retrospective CAISO demand benchmark; not an outage or live control model."""
import argparse
import csv
import hashlib
import io
import json
import statistics
import sys
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path

SOURCE_COMMIT = "b80145df5f92aba56c52ed45281831b93543fb3b"
SOURCE_BLOB = "9cae9594d298147ea901c4c25d3d2df5c44cbe6c"
SOURCE_PATH = "data/release_2019_Oct/balancing_authorities/CISO.csv"
SUBSET_SHA = "d905f375785c1c82f72d6c5978114dedfba8c17249a2b858830bf799602172b9"
START = datetime(2018, 1, 1)
SPLIT = datetime(2018, 7, 1)
HOURS = 8760
DELAY = 48
LOOKBACK = 56 * 24
MIN_CONTEXT = 8
MODELS = ("operator", "weekly_naive", "training_context_mean",
          "rolling_context_mean", "recognition_context_median")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_rows(raw):
    # Accept the exact full archived blob or the exact LF-normalized slice.
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == SOURCE_BLOB:
        lines = raw.decode("utf-8").splitlines()
        raw = ("\n".join([lines[0], *lines[21937:30697]]) + "\n").encode()
    if sha(raw) != SUBSET_SHA:
        raise ValueError("source subset digest mismatch")
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    if len(rows) != HOURS:
        raise ValueError("incomplete hourly population")
    result = []
    for i, row in enumerate(rows):
        t = datetime.fromisoformat(row["date_time"])
        if t != START + timedelta(hours=i):
            raise ValueError("missing, duplicate or reordered hour")
        def positive(field):
            s = row[field]
            if s in ("MISSING", "EMPTY", ""):
                return None
            n = int(s)
            return n if n > 0 else None
        # Never train on a cleaned/imputed outcome, even if present.
        actual = positive("raw demand (MW)") if row["category"] == "OKAY" else None
        forecast = positive("forecast demand (MW)")
        result.append((t, actual, forecast))
    return result


def context(t):
    return t.hour, t.weekday() >= 5


def residual(row):
    _, actual, forecast = row
    return None if actual is None or forecast is None else actual - forecast


def mean_int(values):
    return round(Fraction(sum(values), len(values)))


def median_int(values):
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 else round(Fraction(s[n//2-1] + s[n//2], 2))


def predict(rows, i, static):
    t, _, operator = rows[i]
    if operator is None:
        return None
    # Conservative fixed lag relative to target. Actual publication / revisions
    # not independently timestamped, so this remains retrospective.
    last = i - DELAY
    past = [r for row in rows[max(0, i-LOOKBACK):last+1]
            if context(row[0]) == context(t) and (r := residual(row)) is not None]
    history = static.get(context(t), [])
    weekly = rows[i-168][1] if i >= 168 else None
    if weekly is None or len(past) < MIN_CONTEXT or len(history) < MIN_CONTEXT:
        return None
    return dict(zip(MODELS, (operator, weekly, operator + mean_int(history),
                             operator + mean_int(past), operator + median_int(past))))


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def evaluate(rows):
    split = int((SPLIT-START).total_seconds() // 3600)
    static = {}
    for row in rows[:split-DELAY+1]:
        r = residual(row)
        if r is not None:
            static.setdefault(context(row[0]), []).append(r)
    scores = {m: {"absolute_error_mw_sum": 0, "squared_error_mw2_sum": 0,
                  "signed_error_mw_sum": 0} for m in MODELS}
    counts = {"planned": len(rows)-split, "missing_actual": 0,
              "missing_operator_given_actual": 0, "insufficient_matched_history": 0,
              "evaluated": 0}
    head = "0"*64
    for i in range(split, len(rows)):
        t, actual, operator = rows[i]
        p = predict(rows, i, static)
        if actual is None:
            status = "missing_actual"
        elif operator is None:
            status = "missing_operator_given_actual"
        elif p is None:
            status = "insufficient_matched_history"
        else:
            status = "evaluated"
            for m, prediction in p.items():
                e = prediction-actual
                s = scores[m]
                s["absolute_error_mw_sum"] += abs(e)
                s["squared_error_mw2_sum"] += e*e
                s["signed_error_mw_sum"] += e
        counts[status] += 1
        record = {"target_utc": t.isoformat()+"Z", "status": status,
                  "actual_mw": actual, "predictions_mw": p}
        head = sha(bytes.fromhex(head)+encode(record))
    n = counts["evaluated"]
    if not n or sum(counts[k] for k in counts if k != "planned") != counts["planned"]:
        raise ValueError("empty or inconsistent evaluation")
    for s in scores.values():
        s["n"] = n
        s["mae_mw"] = str(Fraction(s["absolute_error_mw_sum"], n))
        s["mse_mw2"] = str(Fraction(s["squared_error_mw2_sum"], n))
    return {"protocol": "ciso-2018-fixed-v1", "source_commit": SOURCE_COMMIT,
            "source_blob": SOURCE_BLOB, "source_path": SOURCE_PATH,
            "subset_sha256": SUBSET_SHA, "mode": "retrospective-real-records",
            "train_start_utc": START.isoformat()+"Z", "test_start_utc": SPLIT.isoformat()+"Z",
            "end_exclusive_utc": (START+timedelta(hours=HOURS)).isoformat()+"Z",
            "lag_hours": DELAY, "lookback_hours": LOOKBACK, "min_context": MIN_CONTEXT,
            "counts": counts, "scores": scores, "record_chain_sha256": head}


def controls(rows):
    split = int((SPLIT-START).total_seconds() // 3600)
    static = {}
    for row in rows[:split-DELAY+1]:
        r = residual(row)
        if r is not None:
            static.setdefault(context(row[0]), []).append(r)
    i = next(i for i in range(split, len(rows)) if predict(rows, i, static) is not None)
    expected = predict(rows, i, static)
    changed = list(rows)
    for j in range(i-DELAY+1, len(rows)):
        t, a, f = changed[j]
        changed[j] = (t, 999999, f if j == i else 999999)
    if predict(changed, i, static) != expected:
        raise AssertionError("future/embargo leakage")
    if predict(rows[:i+1], i, static) != expected:
        raise AssertionError("prefix mismatch")
    if median_int([1, 2, 100000]) != 2 or mean_int([1,2,100000]) == 2:
        raise AssertionError("robust residual control")
    try:
        read_rows(b"not source")
    except ValueError:
        pass
    else:
        raise AssertionError("changed bytes accepted")
    return ["embargo-and-future-label-mutation", "prefix-invariance",
            "median-outlier-control", "changed-source-rejected"]


def main():
    if sys.version_info[:2] != (3,12):
        raise SystemExit("Python 3.12 required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--verify", type=Path, help="compare exact saved certificate")
    args = parser.parse_args()
    rows = read_rows(args.source.read_bytes())
    result = evaluate(rows)
    result["controls"] = controls(rows)
    result["code_sha256"] = sha(Path(__file__).read_bytes())
    output = json.dumps(result, sort_keys=True, indent=2)+"\n"
    if args.verify and args.verify.read_text() != output:
        raise SystemExit("certificate mismatch")
    print(output, end="")


if __name__ == "__main__":
    main()
