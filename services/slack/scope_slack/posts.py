"""Scheduled posts (build plan 7.4): the Monday review, overnight findings and lead alerts,
each to the channel the deployment configured (`slack.post_to`). A kind with no channel is
skipped. Each proposal is posted with Approve and Reject buttons once, never twice."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import blocks
from .adapter import Persona
from .worker import Worker, persona

SCHEDULES = json.loads((Path(__file__).parents[1] / "schedules.json").read_text())["schedules"]
MAX_APPROVALS_PER_POST = 5


def _new(worker: Worker, actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [a for a in actions if worker.state.approval_message(a["id"]) is None]


def post_scheduled(worker: Worker, kind: str) -> str:
    channel = worker.config.post_to.get(kind)  # type: ignore[call-overload]
    if not channel:
        return f"skipped: no channel set for {kind}"
    adapter = worker.adapter
    if kind == "review":
        reviews = worker.store.reviews(1)
        if not reviews:
            return "skipped: no review yet"
        text, blocks_ = blocks.review(reviews[0])
        adapter.post(channel, text, blocks_, persona("briefing"))
        return "posted review"
    pending = worker.approvals.queue("pending")
    if kind == "findings":
        fresh = _new(worker, [a for a in pending if a.get("agent_id") != "lead_watch"])
        text, blocks_ = blocks.findings(fresh)
        adapter.post(channel, text, blocks_, persona("pipeline_hygiene"))
    elif kind == "leads":
        fresh = _new(worker, [a for a in pending if a.get("agent_id") == "lead_watch"])
        if not fresh:
            return "skipped: no new waiting leads"
        text, blocks_ = blocks.lead_alert(fresh)
        adapter.post(channel, text, blocks_, persona("lead_watch"))
    else:
        raise ValueError(f"unknown post {kind!r}; known: review, findings, leads")
    for action in fresh[:MAX_APPROVALS_PER_POST]:
        worker.ask_for_approval(channel, action)
    return f"posted {kind}: {len(fresh)} item(s)"


__all__ = ["SCHEDULES", "Persona", "post_scheduled"]
