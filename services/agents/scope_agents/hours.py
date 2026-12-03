"""Hours saved (build plan 5.10, design 9.1).

Each definition carries `minutes_saved_per_action`, an editable estimate of the manual work one
accepted action replaces (finding the deal, writing the task, chasing the owner). The total is
plain arithmetic over recorded items, so it can be checked by hand:

- an action counts once a person approved it (or it was approved automatically), and counts
  again for nothing when it is executed;
- a report an agent wrote (the weekly briefing) counts once per report;
- rejected and still-pending proposals count zero.

Overrides come from Settings, so an owner who thinks six minutes is too generous can say four,
and every total recomputes from the same records.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

COUNTED = ("approved", "executed")


def hours_saved(
    actions: list[dict[str, Any]],
    reports: list[dict[str, Any]] = (),  # type: ignore[assignment]
    defaults: dict[str, float] | None = None,
    overrides: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Totals by agent and overall. `defaults` are the definitions' estimates; an action's own
    recorded `minutes_saved` is used when the agent has no default; `overrides` win over both."""
    defaults, overrides = defaults or {}, overrides or {}

    def minutes(agent: str, recorded: float | None) -> float:
        if agent in overrides:
            return float(overrides[agent])
        if agent in defaults:
            return float(defaults[agent])
        return float(recorded or 0)

    by_agent: dict[str, dict[str, float]] = defaultdict(lambda: {"items": 0, "minutes": 0.0})
    for a in actions:
        if a.get("status") not in COUNTED:
            continue
        row = by_agent[a["agent_id"]]
        row["items"] += 1
        row["minutes"] += minutes(a["agent_id"], a.get("minutes_saved"))
    for r in reports:
        row = by_agent[r["agent_id"]]
        row["items"] += 1
        row["minutes"] += minutes(r["agent_id"], r.get("minutes_saved"))
    total = sum(v["minutes"] for v in by_agent.values())
    return {
        "by_agent": {
            k: {"items": int(v["items"]), "minutes": round(v["minutes"], 1)}
            for k, v in sorted(by_agent.items())
        },
        "total_minutes": round(total, 1),
        "total_hours": round(total / 60, 2),
    }
