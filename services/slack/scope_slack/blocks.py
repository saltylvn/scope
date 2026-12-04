"""Block Kit messages (build plan 7.4–7.6). Plain words; numbers carry their period and, for
answers, the query that produced them. Slack's `mrkdwn` escapes `&`, `<` and `>`; anything that
came from a CRM or a person is escaped here so it cannot form a link or a mention.
https://docs.slack.dev/messaging/formatting-message-text/
"""

from __future__ import annotations

from typing import Any

APPROVE = "scope_approve"
REJECT = "scope_reject"
MAX_SQL_CHARS = 2500  # a section's text is capped at 3,000 characters


def escape(text: Any) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def figure(unit: str | None, value: Any) -> str:
    if value is None:
        return "no data"
    v = float(value)
    if unit == "usd":
        return f"${v:,.0f}"
    if unit == "percent":
        return f"{v * 100:.1f}%" if abs(v) <= 1.5 else f"{v:.1f}%"
    if unit == "minutes":
        return f"{v:,.0f} min"
    return f"{v:,.0f}" if v == int(v) else f"{v:,.2f}"


def _section(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _context(text: str) -> dict:
    return {"type": "context", "elements": [{"type": "mrkdwn", "text": text}]}


def answer(result: dict[str, Any], limit_rows: int = 8) -> tuple[str, list[dict]]:
    """An Ask answer: figure, period, a few rows for lists, and the query."""
    if not result.get("answered", True) or result.get("figure") is None and not result.get("rows"):
        text = escape(result.get("text") or "I could not answer that one.")
        return text, [_section(text)]
    head = f"*{escape(result['label'])}:* {figure(result.get('unit'), result.get('figure'))}"
    blocks = [_section(head), _context(f"Period: {escape(result.get('period', ''))}")]
    rows = result.get("rows") or []
    if rows:
        cols = result.get("columns") or []
        lines = [" · ".join(escape(c) for c in r) for r in rows[:limit_rows]]
        more = f"\n…and {len(rows) - limit_rows} more" if len(rows) > limit_rows else ""
        blocks.append(_section("\n".join(f"• {line}" for line in lines) + more))
        if cols:
            blocks.append(_context("Columns: " + escape(", ".join(cols))))
    sql = str(result.get("sql", ""))[:MAX_SQL_CHARS]
    source = (
        "Reviewed question, no AI" if result.get("source") == "rules" else "AI Analyst, checked"
    )
    blocks.append(_context(f"How this was calculated ({source}):\n```{sql}```"))
    return f"{result['label']}: {figure(result.get('unit'), result.get('figure'))}", blocks


def approval(action: dict[str, Any]) -> tuple[str, list[dict]]:
    """A proposed action with Approve and Reject buttons. The button value is the action id;
    the worker re-reads the action from the store and checks the person's role."""
    title = escape(action["title"])
    blocks = [
        _section(f"*{title}*\n{escape(action.get('reason', ''))}"),
        _section(f"> {escape(action.get('preview', ''))}"),
        {
            "type": "actions",
            "block_id": f"approval:{action['id']}",
            "elements": [
                {
                    "type": "button",
                    "action_id": APPROVE,
                    "style": "primary",
                    "text": {"type": "plain_text", "text": "Approve"},
                    "value": action["id"],
                },
                {
                    "type": "button",
                    "action_id": REJECT,
                    "text": {"type": "plain_text", "text": "Reject"},
                    "value": action["id"],
                },
            ],
        },
        _context("Nothing changes in your CRM until a lead or the owner approves."),
    ]
    return f"Needs a decision: {action['title']}", blocks


def decided(action: dict[str, Any]) -> tuple[str, list[dict]]:
    """The approval message after a decision, in Slack or in the app: no buttons left."""
    word = {"approved": "Approved", "rejected": "Rejected", "executed": "Approved and done"}.get(
        action["status"], action["status"].capitalize()
    )
    who = escape(str(action.get("decided_by", "")).removeprefix("slack:"))
    title = escape(action["title"])
    return (
        f"{word}: {action['title']}",
        [_section(f"*{title}*\n{escape(action.get('reason', ''))}"), _context(f"{word} by {who}")],
    )


def review(r: dict[str, Any]) -> tuple[str, list[dict]]:
    lines = [f"• {escape(t['headline'])}" for t in r.get("top", [])[:5]]
    head = f"*Weekly review, {r['week_start']} to {r['week_end']}*"
    text = r.get("narrative") or r.get("summary") or ""
    blocks = [_section(head)]
    if text:
        blocks.append(_section(escape(text)))
    if lines:
        blocks.append(_section("\n".join(lines)))
    blocks.append(_context("Every number links back to its records in Scope."))
    return f"Weekly review, {r['week_start']} to {r['week_end']}", blocks


def findings(actions: list[dict[str, Any]]) -> tuple[str, list[dict]]:
    if not actions:
        return "Nothing new tonight.", [
            _section("Nothing new tonight. Pipeline and clients look tidy.")
        ]
    lines = [f"• {escape(a['title'])}" for a in actions[:10]]
    more = f"\n…and {len(actions) - 10} more in Approvals" if len(actions) > 10 else ""
    n = len(actions)
    head = f"*{n} follow-up{'s' if n != 1 else ''} waiting for a decision*"
    return f"{n} follow-ups waiting", [_section(head), _section("\n".join(lines) + more)]


def lead_alert(actions: list[dict[str, Any]]) -> tuple[str, list[dict]]:
    """Leads waiting past the reply target, from lead watch's open proposals."""
    lines = [f"• {escape(a['title'])}: {escape(a.get('reason', ''))}" for a in actions[:10]]
    n = len(actions)
    head = f"*{n} new lead{'s' if n != 1 else ''} waiting past the reply target*"
    return f"{n} leads waiting", [_section(head), _section("\n".join(lines))]
