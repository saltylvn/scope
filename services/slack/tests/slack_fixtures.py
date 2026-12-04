"""Shared helpers for the Slack tests: a recording Slack transport, a worker over a real
operational table (moto), and the demo marts for Ask."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from scope_agents.actions import Approvals, Proposal
from scope_slack.slack import SlackAdapter
from scope_slack.state import SlackState
from scope_slack.worker import Worker

ORG = "cedar-pine-home"
TEAM = "T0SCOPE"
LEAD, MEMBER, STRANGER = "U0LEAD", "U0MEMBER", "U0NOBODY"
CHAN, QUIET = "C0SALES", "C0QUIET"


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 4, 15, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw) -> None:
        self.now += timedelta(**kw)


class Recorder:
    """Plays Slack's Web API: records each call and answers ok with a new ts."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, method: str, payload: dict) -> dict:
        self.calls.append((method, payload))
        return {"ok": True, "ts": f"1733.{len(self.calls):06d}"}

    def methods(self) -> list[str]:
        return [m for m, _ in self.calls]


def make_worker(table, store, config, recorder, clock, *, ask=None, stage2=None) -> Worker:
    return Worker(
        adapter=SlackAdapter(recorder, config.bot_user),
        state=SlackState(table, ORG, clock),
        config=config,
        store=store,
        approvals=Approvals(store, clock),
        ask=ask or (lambda q: {"answered": False, "source": "none", "text": "No rule."}),
        stage2=stage2,
    )


def propose(store, clock, name="Jessup Residence", agent="client_watch", target_id="182"):
    return Approvals(store, clock).propose(
        Proposal(
            kind="notify_owner",
            target={"type": "client", "id": target_id, "name": name},
            title=f"{name} turned red",
            preview=f"Tell the owner: no reply from {name} in 65 days.",
            reason="No reply or meeting in 65 days; renewal closes in 28 days",
        ),
        agent_id=agent,
        run_id="r1",
        minutes_saved=5,
    )
