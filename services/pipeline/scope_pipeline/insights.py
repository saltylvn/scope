"""Insight cards (build plan 4.5, design §8).

After each pipeline run, every insight becomes a card: a headline, the number, the trend, the
records behind it (a metric id the app can open), and a suggested next step. The cards are
written to the operational table for the API and to `insights.json` for the demo, and Overview
shows them. Phase 5 agents and the Slack digest read the same cards, so there is one place where
"what needs attention" is decided.

Every number on a card is a metric value from metrics.yaml or a record from its records query;
this module only chooses words. Nothing here calls a model.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import duckdb

from .metrics import Catalogue
from .review import fmt


def _money(value: float | None) -> str:
    return fmt("usd", value)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _trend(review: dict[str, Any] | None, measure: str) -> str | None:
    """The weekly review's line for a measure, when it moved enough to be a top change."""
    if not review:
        return None
    for change in review["top"]:
        if change["measure"] == measure:
            return f"Last week: {change['headline']}"
    return None


def build_insights(
    con: duckdb.DuckDBPyConnection,
    catalogue: Catalogue,
    values: dict[str, float | None],
    review: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    def v(metric_id: str) -> float:
        value = values.get(metric_id)
        return float(value) if value is not None else 0.0

    cards = []

    # Pace and the gap (4.1, 4.2)
    pace, gap, goal = values.get("pace"), v("goal_gap"), values.get("revenue_goal")
    if pace is None or not goal:
        cards.append(
            {
                "id": "pace",
                "title": "Pace to goal",
                "headline": "No goal set for this quarter",
                "metric": "revenue_goal",
                "value": None,
                "unit": "percent",
                "trend": None,
                "tone": "info",
                "status": "Set a goal",
                "next_step": "Enter this quarter's revenue goal in Settings to see pace.",
                "screen": "settings",
            }
        )
    else:
        closing = 0
        if gap > 0:
            for row in catalogue.records(con, "forecast_upside"):
                closing += 1
                if float(row["cumulative_upside"]) >= gap:
                    break
        on_pace = gap <= 0
        cards.append(
            {
                "id": "pace",
                "title": "Pace to goal",
                "headline": f"Heading for {pace:.0%} of the {_money(goal)} goal",
                "metric": "weighted_forecast",
                "value": pace,
                "unit": "percent",
                "trend": _trend(review, "won_amount"),
                "tone": "good" if on_pace else "bad",
                "status": "On pace" if on_pace else f"Gap {_money(gap)}",
                "next_step": (
                    "Keep the deals due this quarter moving; the goal is covered."
                    if on_pace
                    else f"Work the {_plural(closing, 'deal')} that would close the "
                    f"{_money(gap)} gap, biggest upside first."
                    if v("forecast_upside") >= gap
                    else f"Even closing every deal due this quarter leaves "
                    f"{_money(gap - v('forecast_upside'))} short: add deals that can close "
                    "by quarter end."
                ),
                "screen": "pipeline",
            }
        )

    # Pipeline hygiene
    stale, past_due = int(v("stale_deals")), int(v("past_due_deals"))
    oldest = catalogue.records(con, "stale_deals")[:1]
    cards.append(
        {
            "id": "hygiene",
            "title": "Pipeline hygiene",
            "headline": f"{_plural(stale, 'stale deal')}, {past_due} past due",
            "metric": "stale_deals",
            "value": stale,
            "unit": "count",
            "trend": _trend(review, "deals_lost"),
            "tone": "caution" if stale + past_due else "good",
            "status": "Clean up" if stale + past_due else "Clean",
            "next_step": (
                f"Start with {oldest[0]['company_name']}: no change in "
                f"{oldest[0]['days_since_touch']} days. Update the stage, or close it as lost."
                if oldest
                else "Nothing stale: every open deal has moved in the last 30 days."
            ),
            "screen": "pipeline",
        }
    )

    # Speed to lead (4.3)
    waiting = int(v("waiting_leads"))
    first = catalogue.records(con, "waiting_leads")[:1]
    cards.append(
        {
            "id": "speed_to_lead",
            "title": "Speed to lead",
            "headline": (
                f"Typical first reply {fmt('minutes', values.get('median_response_minutes'))} "
                f"of business time, {waiting} waiting"
            ),
            "metric": "waiting_leads",
            "value": waiting,
            "unit": "count",
            "trend": _trend(review, "median_response_minutes")
            or _trend(review, "leads_in_target_rate"),
            "tone": "warn" if waiting else "good",
            "status": "Leads waiting" if waiting else "No one waiting",
            "next_step": (
                f"Reply to {first[0]['company_name']} first: waiting "
                f"{fmt('minutes', first[0]['business_minutes_open'])} of business time."
                if first
                else "Every lead from the last 30 days has heard back."
            ),
            "screen": "leads",
        }
    )

    # Client health (4.4)
    at_risk, watch = int(v("clients_at_risk")), int(v("clients_to_watch"))
    red = catalogue.records(con, "clients_at_risk")[:1]
    if red:
        renewal = red[0]["next_renewal_date"]
        when = f" before the renewal on {renewal:%b %-d}" if isinstance(renewal, date) else ""
        step = f"Call {red[0]['name']}{when}: {red[0]['reasons'][0].lower()}."
    elif watch:
        step = f"Check in with the {_plural(watch, 'client')} who have gone quiet for 3 weeks."
    else:
        step = "Every client has replied or met with you in the last 3 weeks."
    cards.append(
        {
            "id": "client_health",
            "title": "Client health",
            "headline": f"{at_risk} at risk, {watch} to watch",
            "metric": "clients_at_risk",
            "value": at_risk,
            "unit": "count",
            "trend": _trend(review, "clients_went_quiet"),
            "tone": "bad" if at_risk else ("caution" if watch else "good"),
            "status": "At risk" if at_risk else ("Watch" if watch else "Healthy"),
            "next_step": step,
            "screen": "clients",
        }
    )

    # The week's biggest change (4.7)
    if review and review["top"]:
        top = review["top"][0]
        cards.append(
            {
                "id": "weekly_review",
                "title": "Weekly review",
                "headline": top["headline"].split(" (last week")[0],
                "metric": None,
                "value": top["value"],
                "unit": top["unit"],
                "trend": review["summary"],
                "tone": {"good": "good", "bad": "bad"}.get(top["tone"], "info"),
                "status": "Better" if top["tone"] == "good" else "Worse",
                "next_step": "Open the weekly review for every change against the 8-week average.",
                "screen": "review",
            }
        )
    return cards
