"""Exercise registration, outcome retention and learning using a synthetic clock.

This demonstration is an executable software control. Its deliberately injected
clock and invented groundwater values do not constitute field observations or
externally witnessed prospective execution.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile

from .store import Store


APP = "water.groundwater_forecast_error"


def _stamp(value):
    return value.isoformat().replace("+00:00", "Z")


def demo_report():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    clock = {"now": _stamp(start)}
    subjects = ("persistent-bias", "already-correct", "bias-disappears")
    with tempfile.TemporaryDirectory(prefix="rkf-prospective-demo-") as temporary:
        store = Store(Path(temporary) / "synthetic.sqlite3", clock=lambda: clock["now"])
        store.add_profile({"id": "synthetic-groundwater", "app_id": APP,
            "name": "Synthetic groundwater control; not an operational threshold",
            "policy": {"max_error": "9", "datum": "synthetic-datum", "unit": "cm"}}, "admin")
        for identifier, kind in (("synthetic-forecast", "forecast"), ("synthetic-observation", "observation")):
            store.add_source({"id": identifier, "kind": kind,
                "reference": "synthetic:prospective-learning-control/" + identifier}, "admin")

        def register(subject, target, key):
            payload = {"profile_id": "synthetic-groundwater", "subject": subject,
                "model_id": "synthetic-source-1", "data_mode": "synthetic", "baseline": "100",
                "learning_rate": "0.2", "min_history": 5, "target_at": _stamp(target),
                "forecast_source_id": "synthetic-forecast", "observation_source_id": "synthetic-observation"}
            preview = store.prospective_preview(APP, payload)
            return store.register_prediction(APP, {**preview["proposal"],
                "expected_count": preview["checkpoint"]["count"],
                "expected_head": preview["checkpoint"]["head"],
                "expected_state_digest": preview["state_digest"],
                "expected_preview_digest": preview["preview_digest"]}, key, "operator")["prediction"]

        # Interleave subjects to keep the server clock monotonic across the one
        # shared ledger. Each prediction is retained before its own outcome.
        for day in range(14):
            date = start + timedelta(days=day)
            target = date + timedelta(hours=1)
            batch = []
            for index, subject in enumerate(subjects):
                clock["now"] = _stamp(date + timedelta(minutes=index + 1))
                batch.append(register(subject, target, f"synthetic-prediction-{day}-{index}"))
            for index, prediction in enumerate(batch):
                clock["now"] = _stamp(date + timedelta(hours=2, minutes=index))
                observation = "110" if index == 0 or (index == 2 and day < 5) else "100"
                store.complete_prediction(prediction["id"], {"observation": observation,
                    "observed_at": _stamp(target + timedelta(minutes=30)),
                    "source_id": "synthetic-observation"}, f"synthetic-outcome-{day}-{index}", "operator")

        clock["now"] = _stamp(start + timedelta(days=14))
        register("persistent-bias", start + timedelta(days=14, hours=1), "synthetic-overdue")
        clock["now"] = _stamp(start + timedelta(days=14, minutes=1))
        register("persistent-bias", start + timedelta(days=21), "synthetic-pending")
        clock["now"] = _stamp(start + timedelta(days=15))
        before = store.verify()
        report = store.prospective_report(APP, data_mode="synthetic")
        after = store.verify()
        if not before["ok"] or before != after:
            raise RuntimeError("Synthetic prospective control failed its unchanged-ledger check.")
        controls = {group["subject"]: {"counts": group["counts"], "metrics": group["metrics"]}
                    for group in report["groups"]}
        return {"demonstration_version": "recognition-prospective-demo-1",
            "evidence_kind": "synthetic", "clock_kind": "injected_simulated_clock",
            "field_validation": "not_established", "fixed_config": {"learning_rate": "0.2", "min_history": 5},
            "controls": controls, "report": report,
            "verified_checkpoint": {"count": before["count"], "head": before["head"]},
            "report_preserved_checkpoint": True,
            "scope": "Forty-two invented outcomes and two unresolved forecasts exercise the actual registration and completion APIs. No field observations or external timestamp attestation."}
