"""Shared paths, local clock convention and versioned decision policy."""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("CIVI_DATA", ROOT / "data"))
MODEL = Path(os.getenv("CIVI_MODEL", ROOT / "models" / "route-v2.json.gz"))
SEED = int(os.getenv("CIVI_SEED", "42"))
IST = timezone(timedelta(hours=5, minutes=30))
VERSION = "route-v2"
DEPTS = ["Water Supply", "Roads", "Electricity", "Sanitation", "Health", "Police"]
POLICY = {
    "text": 0.55,
    "place": 0.35,
    "recency": 0.10,
    "days": 30,
    "minimum": 0.45,
    "strong": 0.70,
    "tie": 0.08,
    "cross_days": 7,
    "route_review": 0.60,
}


def now():
    return datetime.now(IST).isoformat(timespec="microseconds")


def instant(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        if not 2000 <= dt.year <= 2100:
            raise ValueError
        return dt.astimezone(IST).isoformat(timespec="seconds")
    except (ValueError, TypeError, OverflowError):
        raise ValueError("Enter a valid scenario date and time between 2000 and 2100.") from None
