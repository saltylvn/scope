"""What Scope can chime in about (stage 1 of chime-in): the records behind open proposals and
the insight cards. Each topic carries the insight text, and stage 2 may only use that text."""

from __future__ import annotations

from typing import Any

from .chime import Topic

CARD_WORDS: dict[str, tuple[str, ...]] = {
    "pace": ("pace", "forecast", "quarterly goal", "revenue goal"),
    "hygiene": ("stale deals", "stale deal", "pipeline hygiene", "past due"),
    "speed_to_lead": ("speed to lead", "new leads", "lead response", "response time"),
    "client_health": ("client health", "at risk", "churn"),
    "weekly_review": ("weekly review", "last week"),
}


def topics(cards: list[dict[str, Any]], pending: list[dict[str, Any]]) -> list[Topic]:
    out: list[Topic] = []
    for card in cards:
        insight = ". ".join(
            str(card[k]) for k in ("headline", "status", "next_step") if card.get(k)
        )
        names = (str(card.get("title", "")).lower(), *CARD_WORDS.get(card.get("id", ""), ()))
        out.append(Topic(f"metric:{card.get('id')}", tuple(n for n in names if n), insight))
    for a in pending:
        target = a.get("target") or {}
        name = str(target.get("name", "")).strip()
        if len(name) < 3:
            continue
        out.append(
            Topic(
                f"{target.get('type')}:{target.get('id')}", (name,), f"{a['title']}. {a['reason']}"
            )
        )
    return out
