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

import json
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


# ---------------------------------------------------------------- analyst (6.3)

NO_ANSWER = (
    "I could not answer that from the data with a figure I can check. Try one of the example "
    "questions, or ask about deals, leads, clients, or the weekly numbers."
)


def analyst_rules(ctx: RunContext, s: Settings) -> Outcome:
    """With no model, the Analyst answers only the reviewed questions (`ask_rules`), which the
    Ask screen and `analyst.ask` try before the model. Anything else gets this note."""
    return Outcome(json.dumps({"answered": False, "text": NO_ANSWER}), False)


def _cells(rows: list[list[Any]]) -> list[float]:
    out = []
    for row in rows:
        for v in row:
            if isinstance(v, int | float) and not isinstance(v, bool):
                out.append(float(v))
    return out


def _squash(sql: str) -> str:
    return re.sub(r"\s+", " ", sql.strip().rstrip(";")).strip().lower()


def analyst_check(ctx: RunContext, s: Settings, text: str) -> Outcome:
    """Accept the model's answer only if its figure came from a query that ran in this run.

    The model must reply with JSON: figure, label, period, sql. The sql must be one the guard
    ran (so the figure is not from memory or invention), and the figure must be a value in that
    query's result, or its row count. Otherwise the person sees NO_ANSWER, not a guess.
    """
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        reply = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        reply = None
    if not isinstance(reply, dict) or not str(reply.get("period", "")).strip():
        return Outcome(json.dumps({"answered": False, "text": NO_ANSWER}), False, "not JSON")
    ran = {_squash(q["sql"]): q for q in ctx.queries}
    query = ran.get(_squash(str(reply.get("sql", ""))))
    if query is None:
        return Outcome(json.dumps({"answered": False, "text": NO_ANSWER}), False, "sql did not run")
    figure = reply.get("figure")
    ok = isinstance(figure, int | float) and not isinstance(figure, bool)
    if ok:
        candidates = [*_cells(query["rows"]), float(len(query["rows"]))]
        ok = any(abs(float(figure) - c) < 0.005 for c in candidates)
    if not ok:
        return Outcome(
            json.dumps({"answered": False, "text": NO_ANSWER}), False, "figure not in result"
        )
    answer = {
        "answered": True,
        "figure": figure,
        "label": str(reply.get("label", ""))[:120],
        "period": str(reply["period"])[:200],
        "sql": query["sql"],
        "columns": query["columns"],
        "rows": query["rows"][:50],
    }
    return Outcome(json.dumps(answer), True)


# ---------------------------------------------------------------- chime-in (7.7)

CHIME_MAX_WORDS = 60


def chime_in_rules(ctx: RunContext, s: Settings) -> Outcome:
    """With no model there is no stage 2, so Scope stays quiet: chime-in needs the model's
    judgement that a reply would help (design §10)."""
    return Outcome(json.dumps({"helpful": False, "confidence": 0, "reply": ""}), False)


def chime_in_check(ctx: RunContext, s: Settings, text: str) -> Outcome:
    """Accept a reply only if it is short, says it would help, and every number in it is one
    the insight states. Anything else keeps Scope quiet."""
    quiet = chime_in_rules(ctx, s).text
    try:
        out = json.loads(text)
        helpful = out["helpful"] is True
        confidence = float(out.get("confidence", 0))
        reply = str(out.get("reply", "")).strip()
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return Outcome(quiet, False, "not JSON")
    if not helpful or not reply:
        return Outcome(quiet, False, "model said a reply would not help")
    if len(reply.split()) > CHIME_MAX_WORDS:
        return Outcome(quiet, False, f"reply too long ({len(reply.split())} words)")
    insight = (ctx.chime or {}).get("insight", "")
    allowed = {_norm(t) for t in NUMBER.findall(insight)}
    bad = [t for t in NUMBER.findall(reply) if _norm(t) not in allowed]
    if bad:
        return Outcome(quiet, False, f"unsupported numbers {bad[:5]}")
    return Outcome(
        json.dumps({"helpful": True, "confidence": max(0.0, min(confidence, 1.0)), "reply": reply}),
        True,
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
    "analyst": Logic(analyst_rules, analyst_check),
    "chime_in": Logic(chime_in_rules, chime_in_check),
}
