"""Hours saved (build plan 5.10): totals equal the sum of recorded actions."""

from __future__ import annotations

import random

from scope_agents.hours import hours_saved


def test_totals_equal_the_sum_of_counted_actions():
    rng = random.Random(7)  # noqa: S311 - test data, not security
    statuses = ["pending", "approved", "rejected", "executed", "failed"]
    actions = [
        {
            "agent_id": rng.choice(["a", "b"]),
            "status": rng.choice(statuses),
            "minutes_saved": rng.choice([3, 5, 6]),
        }
        for _ in range(200)
    ]
    out = hours_saved(actions)
    expected = sum(a["minutes_saved"] for a in actions if a["status"] in ("approved", "executed"))
    assert out["total_minutes"] == expected
    assert sum(v["minutes"] for v in out["by_agent"].values()) == expected
    assert out["total_hours"] == round(expected / 60, 2)


def test_overrides_and_reports():
    actions = [{"agent_id": "a", "status": "approved", "minutes_saved": 6}] * 3
    reports = [{"agent_id": "briefing", "minutes_saved": 20}]
    out = hours_saved(actions, reports, defaults={"a": 6}, overrides={"a": 4})
    assert out["by_agent"] == {
        "a": {"items": 3, "minutes": 12.0},
        "briefing": {"items": 1, "minutes": 20.0},
    }
    assert out["total_minutes"] == 32


def test_rejected_and_pending_count_zero():
    acts = [{"agent_id": "a", "status": s, "minutes_saved": 9} for s in ("pending", "rejected")]
    assert hours_saved(acts)["total_minutes"] == 0
