"""Run three public synthetic learning controls in a disposable private store.

The examples are intentionally simple: a constant forecast bias, a perfect
source forecast, and a bias that disappears after warm-up. They test both benefit
and harm. No measured groundwater record, model tuning or field claim is used.
"""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def demo_report():
    """Ingest 42 synthetic observations, verify the store and replay learning.

    Store record IDs and the resulting audit head are fresh for each execution;
    the declared input values, predictions and loss comparisons are repeatable.
    Nothing is added to an existing application database.
    """
    from .contracts import evaluate
    from .store import Store

    if sys.version_info[:2] != (3, 12):
        raise ValueError("The learning demo requires Python 3.12.")
    app_id = "water.groundwater_forecast_error"
    start = datetime(2026, 12, 17, tzinfo=timezone.utc)
    clock = [start.isoformat().replace("+00:00", "Z")]
    cases = [
        {"subject": "synthetic-persistent-bias", "name": "persistent_bias",
         "description": "All fourteen observations are 110 cm while the supplied forecast is 100 cm."},
        {"subject": "synthetic-perfect-source", "name": "perfect_source",
         "description": "All fourteen observations and supplied forecasts are 100 cm."},
        {"subject": "synthetic-bias-disappears", "name": "bias_disappears",
         "description": "The first five observations are 110 cm, then nine are 100 cm; the source forecast stays 100 cm."},
    ]
    with TemporaryDirectory(prefix="recognition-learning-demo-") as temporary:
        store = Store(Path(temporary) / "evidence.sqlite3", clock=lambda: clock[0])
        store.add_profile({"id": "synthetic-water-policy", "app_id": app_id,
                           "name": "Synthetic learning controls only",
                           "policy": {"max_error": "20", "datum": "synthetic-datum", "unit": "cm"}}, "admin")
        for case in cases:
            store.add_source({"id": case["subject"] + "-source", "kind": "report",
                              "reference": "synthetic:" + case["name"], "subject": case["subject"]}, "admin")
        for index in range(14):
            issued = start + timedelta(minutes=10 + 30 * index)
            target, observed = issued + timedelta(minutes=5), issued + timedelta(minutes=10)
            clock[0] = observed.isoformat().replace("+00:00", "Z")
            for case in cases:
                outcome = "110" if case["name"] == "persistent_bias" or (case["name"] == "bias_disappears" and index < 5) else "100"
                payload = {"app_id": app_id, "profile_id": "synthetic-water-policy",
                           "subject": case["subject"], "occurred_at": clock[0],
                           "sources": [case["subject"] + "-source"],
                           "inputs": {"forecast_value": "100", "observed_value": outcome,
                                      "datum": "synthetic-datum", "model_id": "synthetic-constant-source",
                                      "unit": "cm", "prediction_issued_at": issued.isoformat().replace("+00:00", "Z"),
                                      "target_at": target.isoformat().replace("+00:00", "Z"), "observed_at": clock[0]}}
                store.ingest(payload, case["name"] + "-" + str(index), "operator", evaluate)
        before = store.verify()
        if not before["ok"]:
            raise RuntimeError("The disposable demo ledger failed integrity verification.")
        learned = store.learning_report(app_id, learning_rate="0.2", min_history=5)
        after = store.verify()
        if after != before:
            raise RuntimeError("A learning report unexpectedly changed the disposable evidence store.")
        indexed = {group["subject"]: group for group in learned["groups"]}
        for case in cases:
            group = indexed[case["subject"]]
            case.update(evaluated=group["counts"]["evaluated"], scored=group["counts"]["scored"],
                        baseline_mae=group["metrics"]["baseline"], adaptive_mae=group["metrics"]["adaptive"],
                        comparison=group["metrics"]["comparison"])
        return {"demo_version": "recognition-learning-demo-1", "synthetic": True,
                "field_validation": "not_established", "temporary_store_only": True,
                "integrity_verified": True, "read_only_report_verified": True,
                "configuration": {"learning_rate": "0.2", "min_history": 5,
                                  "configured_before_outcomes": True},
                "cases": cases, "report": learned,
                "interpretation": "A fixed learner helps the biased control, ties the perfect source, and harms the post-warm-up drift control. These are software controls, not measured application performance."}


def main():
    try:
        print(json.dumps(demo_report(), ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2))
        return 0
    except (ValueError, RuntimeError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
