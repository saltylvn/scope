"""Rule logic and output checks for the version 1 agents (build plan 5.6-5.8, design 9.2).

Each agent has two pieces of code beside its definition:

- `rules(ctx, settings)`: rule-based output with no model. Runs when the agent's mode is
  `rules`, when the budget is used up, and when a model run fails (design 9.5).
- `check(ctx, settings, text)`: the reviewer that runs after a model run. It verifies the output
  against the data in code and either accepts it, fills the gaps, or rejects it for the rule
  output. Nothing the model writes reaches a person unchecked.

Both return an `Outcome`: the text a person reads and whether the model's text was kept.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .tools import RunContext, list_metric_records, make_proposal


@dataclass(frozen=True)
class Outcome:
    text: str
    model_text_kept: bool
    note: str = ""


Settings = dict[str, Any]


def _records(ctx: RunContext, metric_id: str, limit: int = 15) -> list[dict[str, Any]]:
    out = list_metric_records(ctx, metric_id, limit)
    return out.get("records", [])


def _money(v: Any) -> str:
    return f"${float(v):,.0f}" if v is not None else "no amount"


def _covered(ctx: RunContext, kind: str) -> set[str]:
    return {p["target"]["id"] for p in ctx.proposals if p.get("kind") == kind}


# ---------------------------------------------------------------- pipeline hygiene (5.6)


def _hygiene_proposals(ctx: RunContext, s: Settings) -> int:
    made = 0
    limit = int(s["max_proposals"])
    stale_done = _covered(ctx, "create_task")
    for d in _records(ctx, "stale_deals", limit):
        if d["id"] in stale_done or made >= limit:
            continue
        make_proposal(
            ctx,
            kind="create_task",
            target={"type": "deal", "id": d["id"], "name": d["company_name"]},
            title=f"Follow up on {d['company_name']} ({d['stage']})",
            preview=(
                f"Task for {d['owner_name']}: call or email {d['company_name']} about the "
                f"{_money(d['amount'])} deal and agree a next step."
            ),
            reason=f"No stage change or activity in {d['days_since_touch']} days.",
        )
        made += 1
    due_done = _covered(ctx, "update_close_date")
    for d in _records(ctx, "past_due_deals", limit):
        if d["id"] in due_done or made >= limit:
            continue
        make_proposal(
            ctx,
            kind="update_close_date",
            target={"type": "deal", "id": d["id"], "name": d["company_name"]},
            title=f"Confirm the close date for {d['company_name']}",
            preview=(
                f"Ask {d['owner_name']} to confirm a new close date; the current one, "
                f"{d['close_date']}, has passed."
            ),
            reason=f"Expected to close {d['close_date']} and still open.",
        )
        made += 1
    return made


def hygiene_rules(ctx: RunContext, s: Settings) -> Outcome:
    _hygiene_proposals(ctx, s)
    n = len(ctx.proposals)
    text = (
        f"{n} follow-up{'s' if n != 1 else ''} proposed for stale or past-due deals."
        if n
        else "No stale or past-due deals tonight."
    )
    return Outcome(text, False)


def hygiene_check(ctx: RunContext, s: Settings, text: str) -> Outcome:
    """Every stale and past-due deal (up to the cap) gets a proposal, whatever the model did."""
    before = len(ctx.proposals)
    filled = _hygiene_proposals(ctx, s)
    note = f"rules added {filled} the model missed" if filled else ""
    n = len(ctx.proposals)
    summary = f"{n} follow-up{'s' if n != 1 else ''} proposed for stale or past-due deals."
    if not text.strip():
        return Outcome(summary, False, note)
    if filled:
        # The model's own count is now short; say what was added so the total adds up.
        more = f"{filled} more {'was' if filled == 1 else 'were'} added from the rules"
        text = f"{text.strip()} {more}, so {summary[0].lower()}{summary[1:]}"
    return Outcome(text.strip(), before > 0, note)


# ---------------------------------------------------------------- briefing (5.7)

NUMBER = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")


def _norm(token: str) -> str:
    return token.replace(",", "").rstrip(".")


def allowed_numbers(review: dict[str, Any]) -> set[str]:
    """Every number written in the review's own headlines and summary."""
    text = " ".join(
        [review.get("summary", "")] + [m["headline"] for m in review.get("measures", [])]
    )
    text += f" {review.get('week_start', '')} {review.get('week_end', '')}"
    return {_norm(t) for t in NUMBER.findall(text)} | {"8"}


def unsupported_numbers(text: str, review: dict[str, Any]) -> list[str]:
    allowed = allowed_numbers(review)
    return [t for t in NUMBER.findall(text) if _norm(t) not in allowed]


def briefing_rules(ctx: RunContext, s: Settings) -> Outcome:
    review = ctx.review
    if not review:
        return Outcome("No weekly review yet: the pipeline needs nine weeks of history.", False)
    top = review.get("top", [])
    if not top:
        return Outcome(review["summary"], False)
    good = [c["headline"] for c in top if c["tone"] == "good"]
    bad = [c["headline"] for c in top if c["tone"] == "bad"]
    parts = [f"Week of {review['week_start']}. {review['summary']}"]
    if good:
        parts.append("Going well: " + "; ".join(good) + ".")
    if bad:
        parts.append("Needs attention: " + "; ".join(bad) + ".")
    return Outcome(" ".join(parts), False)


def briefing_check(ctx: RunContext, s: Settings, text: str) -> Outcome:
    """Every number in the narrative must be one the review states (build plan 5.7)."""
    if not ctx.review:
        return briefing_rules(ctx, s)
    words = len(text.split())
    if not text.strip() or words > int(s["max_words"]):
        out = briefing_rules(ctx, s)
        return Outcome(out.text, False, f"model text rejected: {words} words")
    bad = unsupported_numbers(text, ctx.review)
    if bad:
        out = briefing_rules(ctx, s)
        return Outcome(out.text, False, f"model text rejected: unsupported numbers {bad[:5]}")
    return Outcome(text.strip(), True)


# ---------------------------------------------------------------- lead watch (5.8)


def _via(source: Any) -> str:
    return f" (from {str(source).replace('_', ' ')})" if source else ""


def _business_time(minutes: Any) -> str:
    m = float(minutes or 0)
    if m < 120:
        return f"{m:.0f} business minutes"
    return f"{m / 60:.0f} business hours"


def lead_watch_rules(ctx: RunContext, s: Settings) -> Outcome:
    overdue = [r for r in _records(ctx, "waiting_leads") if r.get("is_overdue")]
    for r in overdue:
        make_proposal(
            ctx,
            kind="notify_owner",
            target={"type": "lead", "id": r["id"], "name": r["company_name"]},
            title=f"New lead from {r['company_name']} is waiting",
            preview=(
                f"{r['company_name']}{_via(r.get('source'))} has had no call or email for "
                f"{_business_time(r['business_minutes_open'])}."
            ),
            reason=f"Past the {s['target_minutes']}-minute response target.",
        )
    n = len(overdue)
    return Outcome(
        f"{n} lead{'s' if n != 1 else ''} past the response target." if n else "No leads waiting.",
        False,
    )


# ---------------------------------------------------------------- client watch (5.8)


def client_watch_rules(ctx: RunContext, s: Settings) -> Outcome:
    flagged = 0
    for metric, colour in (("clients_at_risk", "red"), ("clients_to_watch", "yellow")):
        for r in _records(ctx, metric):
            make_proposal(
                ctx,
                kind="notify_owner",
                target={"type": "client", "id": r["id"], "name": r["name"]},
                title=f"{r['name']} turned {colour}",
                preview=(
                    f"Tell {r['owner_name']}: no reply or meeting with {r['name']} in "
                    f"{r['days_since_two_way']} days."
                ),
                reason="; ".join(r.get("reasons") or []) or f"health is {colour}",
            )
            flagged += 1
    return Outcome(
        f"{flagged} client{'s' if flagged != 1 else ''} flagged." if flagged else "All clients OK.",
        False,
    )


@dataclass(frozen=True)
class Logic:
    rules: Callable[[RunContext, Settings], Outcome]
    check: Callable[[RunContext, Settings, str], Outcome] | None = None


LOGIC: dict[str, Logic] = {
    "pipeline_hygiene": Logic(hygiene_rules, hygiene_check),
    "briefing": Logic(briefing_rules, briefing_check),
    "lead_watch": Logic(lead_watch_rules),
    "client_watch": Logic(client_watch_rules),
}
