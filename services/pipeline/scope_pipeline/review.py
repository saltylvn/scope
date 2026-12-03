"""The weekly business review, rule-based (build plan 4.7, design §8).

Each review takes one complete week from the `weekly` mart and compares every measure with the
week before and with the average of the eight weeks before it. The measures that moved most
against their own average are the review's top changes. Nothing here is a model call: the
Phase 5 briefing agent turns these comparisons into a narrative, and every claim it makes must
map back to a value in this structure.

Why the average and not just last week: one quiet week after a busy one is noise. A change is
only "top" when it stands out against two months of the company's own history.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any, Literal

import duckdb

Unit = Literal["usd", "count", "minutes", "percent"]
AVERAGE_WEEKS = 8
REVIEWS = 4
TOP_THRESHOLD = 0.25
TOP_LIMIT = 5


@dataclass(frozen=True)
class Measure:
    column: str
    label: str
    unit: Unit
    higher_is_better: bool
    # The smallest average a change is measured against, so 1 deal against an average of 0.1
    # does not read as a 900% jump.
    floor: float


MEASURES = (
    Measure("pipeline_created_amount", "Pipeline created", "usd", True, 1000),
    Measure("deals_created", "Deals created", "count", True, 2),
    Measure("won_amount", "Revenue won", "usd", True, 1000),
    Measure("deals_won", "Deals won", "count", True, 2),
    Measure("deals_lost", "Deals lost", "count", False, 2),
    Measure("new_leads", "New leads", "count", True, 2),
    Measure("median_response_minutes", "Typical first reply", "minutes", False, 15),
    Measure("leads_in_target_rate", "Leads answered in target", "percent", True, 0.2),
    Measure("clients_went_quiet", "Clients that went quiet", "count", False, 1),
)


def fmt(unit: Unit, value: float | None) -> str:
    if value is None:
        return "none"
    if unit == "usd":
        return f"${value:,.0f}"
    if unit == "percent":
        return f"{value * 100:.0f}%"
    if unit == "minutes":
        return f"{value:.0f} min" if value < 60 else f"{value / 60:.1f} h"
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.1f}"


@dataclass(frozen=True)
class Change:
    measure: str
    label: str
    unit: Unit
    value: float | None
    previous: float | None
    average: float | None
    vs_average: float | None  # relative change against the 8-week average
    direction: Literal["up", "down", "flat"]
    tone: Literal["good", "bad", "neutral"]
    score: float
    headline: str


def compare(m: Measure, value: float | None, previous: float | None, history: list) -> Change:
    known = [h for h in history if h is not None]
    average = round(sum(known) / len(known), 4) if known else None
    if value is None or average is None:
        headline = f"{m.label}: {fmt(m.unit, value)} (not enough history)"
        return Change(
            m.column, m.label, m.unit, value, previous, average, None, "flat", "neutral", 0.0,
            headline,
        )  # fmt: skip
    delta = value - average
    score = abs(delta) / max(abs(average), m.floor)
    vs_average = round(delta / average, 4) if average else None
    direction = "flat" if score < 0.05 else ("up" if delta > 0 else "down")
    better = (delta > 0) == m.higher_is_better
    tone = "neutral" if direction == "flat" else ("good" if better else "bad")
    if direction == "flat":
        against = f"in line with the 8-week average of {fmt(m.unit, average)}"
    elif vs_average is not None and abs(vs_average) < 10:
        against = (
            f"{direction} {abs(vs_average) * 100:.0f}% on the 8-week average "
            f"of {fmt(m.unit, average)}"
        )
    else:
        against = f"{direction} from an 8-week average of {fmt(m.unit, average)}"
    headline = f"{m.label}: {fmt(m.unit, value)}, {against} (last week {fmt(m.unit, previous)})"
    return Change(
        m.column, m.label, m.unit, value, previous, average, vs_average, direction, tone,
        round(score, 4), headline,
    )  # fmt: skip


def review_week(rows: list[dict[str, Any]], index: int) -> dict[str, Any]:
    """The review of `rows[index]`, given weekly rows oldest first."""
    if index < AVERAGE_WEEKS:
        raise ValueError(f"week {index} has fewer than {AVERAGE_WEEKS} weeks before it")
    week = rows[index]
    changes = []
    for m in MEASURES:
        history = [r[m.column] for r in rows[index - AVERAGE_WEEKS : index]]
        changes.append(compare(m, week[m.column], rows[index - 1][m.column], history))
    top = sorted(
        (c for c in changes if c.score >= TOP_THRESHOLD and c.direction != "flat"),
        key=lambda c: (-c.score, c.measure),
    )[:TOP_LIMIT]
    start: date = week["week"]
    return {
        "week_start": start.isoformat(),
        "week_end": (start + timedelta(days=6)).isoformat(),
        "top": [asdict(c) for c in top],
        "measures": [asdict(c) for c in changes],
        "summary": (
            f"{len(top)} measure{'s' if len(top) != 1 else ''} moved more than "
            f"{TOP_THRESHOLD:.0%} from the 8-week average."
            if top
            else f"A steady week: nothing moved more than {TOP_THRESHOLD:.0%} "
            "from the 8-week average."
        ),
        # Written by the briefing agent in Phase 5; until then the review is the list above.
        "narrative": None,
    }


def weekly_rows(con: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    cur = con.execute("SELECT * FROM weekly ORDER BY week")
    cols = [d[0] for d in cur.description]
    # counts arrive as int and sums as float; the review treats every measure as a float
    return [
        {k: v if k == "week" or v is None else float(v) for k, v in zip(cols, r, strict=True)}
        for r in cur.fetchall()
    ]


def weekly_reviews(con: duckdb.DuckDBPyConnection, count: int = REVIEWS) -> list[dict[str, Any]]:
    """The latest `count` weekly reviews, newest first."""
    rows = weekly_rows(con)
    first = max(AVERAGE_WEEKS, len(rows) - count)
    return [review_week(rows, i) for i in range(len(rows) - 1, first - 1, -1)]
