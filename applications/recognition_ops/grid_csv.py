"""Strict flat-CSV adapter for a registered power-grid pilot.

Missing rows remain absent. In particular, neither missing forecasts nor missing
outcomes are converted to false. The retained pilot supplies the profile and
source identifiers; its transaction validates membership before accepting data.
"""

import csv
import io
import json

from .store import ValidationError


REQUIRED_COLUMNS = (
    "request_id", "subject", "occurred_at", "forecast_window_start",
    "forecast_window_end", "warning_issued_at", "prediction", "observation",
    "observed_at", "observation_complete",
)
OPTIONAL_COLUMNS = ("supersedes", "sources_json")


def _invalid():
    raise ValidationError(
        "Invalid pilot CSV: use unique documented columns, explicit true/false values, "
        "and 1 to 100 complete rows. Blank observations remain unknown.",
        "invalid_grid_csv",
    ) from None


def _boolean(value, *, nullable=False):
    if nullable and value == "":
        return None
    if value not in ("true", "false"):
        _invalid()
    return value == "true"


def parse_grid_csv(raw: bytes, plan: dict) -> list[dict]:
    """Return ordinary batch items without evaluating or writing any record."""
    if not isinstance(raw, bytes) or len(raw) > 1_048_576:
        _invalid()
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        columns = reader.fieldnames or []
        if (len(columns) != len(set(columns))
                or not set(REQUIRED_COLUMNS) <= set(columns)
                or set(columns) - set(REQUIRED_COLUMNS) - set(OPTIONAL_COLUMNS)):
            _invalid()
        items = []
        for row in reader:
            if (len(items) >= 100 or None in row
                    or any(value is None or "\x00" in value for value in row.values())):
                _invalid()
            prediction = _boolean(row["prediction"])
            observation = _boolean(row["observation"], nullable=True)
            complete = _boolean(row["observation_complete"])
            observed_at = row["observed_at"] or None
            # An incomplete/unknown value is still kept explicitly. The core
            # contract determines whether this evidence can be evaluated.
            sources = [plan["forecast_source_id"]]
            if complete or observation is not None or observed_at is not None:
                sources.append(plan["observation_source_id"])
            if row.get("sources_json"):
                extra = json.loads(row["sources_json"])
                if (not isinstance(extra, list) or len(extra) > 32
                        or any(not isinstance(value, str) for value in extra)
                        or len(set(extra)) != len(extra)):
                    _invalid()
                sources.extend(source for source in extra if source not in sources)
            if len(sources) > 32:
                _invalid()
            payload = {
                "app_id": "grid.warning_outcome",
                "profile_id": plan["profile_id"],
                "subject": row["subject"],
                "occurred_at": row["occurred_at"],
                "sources": sources,
                "inputs": {
                    "prediction": prediction, "observation": observation,
                    "forecast_window_start": row["forecast_window_start"],
                    "forecast_window_end": row["forecast_window_end"],
                    "warning_issued_at": row["warning_issued_at"],
                    "observed_at": observed_at, "observation_complete": complete,
                },
            }
            if row.get("supersedes"):
                payload["supersedes"] = row["supersedes"]
            items.append({"request_id": row["request_id"], "payload": payload})
        if not items:
            _invalid()
        return items
    except (UnicodeError, csv.Error, ValueError, TypeError, RecursionError):
        _invalid()
