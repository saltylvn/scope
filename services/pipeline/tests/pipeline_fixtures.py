"""Shared facts and helpers for the pipeline tests (imported by the tests and conftest.py)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from scope_pipeline.metrics import marts_connection

TODAY = date(2026, 12, 2)
NOW = datetime.combine(TODAY + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
Q_START = datetime(2026, 10, 1, tzinfo=UTC)
Q_END = date(2026, 12, 31)
ORGS = ("lumen-lark-creative", "ridgeline-managed-it", "cedar-pine-home")
TIME_ZONES = {
    "lumen-lark-creative": "America/Los_Angeles",
    "ridgeline-managed-it": "America/Denver",
    "cedar-pine-home": "America/Chicago",
}


def business_minutes(start: datetime, end: datetime, tz: str) -> float:
    """Minutes between two instants that fall Monday to Friday, 9:00 to 17:00 local time (the
    default settings), walked one local day at a time."""
    zone = ZoneInfo(tz)
    a = start.astimezone(zone).replace(tzinfo=None)
    b = end.astimezone(zone).replace(tzinfo=None)
    total = 0.0
    day = datetime(a.year, a.month, a.day)
    while day <= b:
        if day.isoweekday() <= 5:
            lo = max(a, day + timedelta(hours=9))
            hi = min(b, day + timedelta(hours=17))
            total += max(0.0, (hi - lo).total_seconds() / 60)
        day += timedelta(days=1)
    return total


def con_for(demo, org):
    return marts_connection(demo / org / "marts")
