"""The CDK stack's agent schedules match the definitions (build plan 5.3)."""

from __future__ import annotations

import json
from pathlib import Path

from scope_agents.definitions import library

SCHEDULES = Path(__file__).resolve().parents[1] / "schedules.json"


def test_schedules_match_definitions():
    listed = {s["agent"]: s["cron"] for s in json.loads(SCHEDULES.read_text())["schedules"]}
    defined = {d.id: d.trigger.cron for d in library().values() if d.trigger.kind == "schedule"}
    assert listed == defined
