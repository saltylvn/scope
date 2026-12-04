"""The demo's Slack thread (build plan 7.8), rendered from real bot output.

    PYTHONPATH=... uv run python -m scope_slack.demo --demo dist/demo

For each demo company this runs the real Slack worker, with models off, against an in-process
DynamoDB fake (moto) and a recording stand-in for Slack's Web API. In order:
the overnight findings with their Approve and Reject buttons, the Monday review, lead alerts,
an example question asked by mention (answered by a reviewed question), and a lead approving
one finding from Slack. What the worker sent is written to `<org>/slack.json` exactly as it
would reach Slack; the web app draws it as a channel. Nothing is sent anywhere and nothing costs.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from scope_agents.actions import Approvals
from scope_agents.demo import _demo_table, company_agents
from scope_common.store import OpsStore
from scope_pipeline import ask_rules
from scope_pipeline.ask import AskDatabase

from . import blocks
from .adapter import Incoming
from .config import SlackConfig
from .posts import post_scheduled
from .slack import SlackAdapter
from .state import SlackState
from .worker import Worker

TEAM, CHANNEL, LEAD = "T0DEMO", "C0SALES", "U0LEAD"
QUESTION = "What's our total open pipeline right now?"


class Recording:
    """Plays Slack's Web API and keeps what Scope sent, with a clock the script moves."""

    def __init__(self, start: datetime) -> None:
        self.now = start
        self.calls: list[dict[str, Any]] = []

    def __call__(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.now += timedelta(seconds=2)
        ts = f"{self.now.timestamp():.6f}"
        self.calls.append({"method": method, "ts": ts, **payload})
        return {"ok": True, "ts": ts}


def channel_view(calls: list[dict[str, Any]], question: dict[str, Any]) -> list[dict[str, Any]]:
    """Top-level messages with their threads, updates applied in order. Notes shown to one
    person (`chat.postEphemeral`) are left out, as Slack would for everyone else."""
    messages: dict[str, dict[str, Any]] = {question["ts"]: question}
    replies: dict[str, list[dict[str, Any]]] = {}
    for c in calls:
        # For chat.update, `ts` names the message being changed (the payload's own field).
        if c["method"] == "chat.update" and c["ts"] in messages:
            messages[c["ts"]].update({"text": c["text"], "blocks": c["blocks"], "edited": True})
        elif c["method"] == "chat.postMessage":
            m = {
                "ts": c["ts"],
                "persona": c.get("username", "Scope"),
                "icon": c.get("icon_emoji", ""),
                "text": c["text"],
                "blocks": c.get("blocks", []),
            }
            if c.get("thread_ts"):
                replies.setdefault(c["thread_ts"], []).append(m)
            else:
                messages[c["ts"]] = m
    out = sorted(messages.values(), key=lambda m: float(m["ts"]))
    for m in out:
        m["thread"] = replies.get(m["ts"], [])
    return out


def company_slack(company: Path, as_of: datetime, time_zone: str, table: Any) -> dict[str, Any]:
    org = company.name
    store = OpsStore(table, org)
    company_agents(company, as_of, table)  # real proposals in the queue, from the rules
    reviews = json.loads((company / "reviews.json").read_text())
    if reviews:
        store.put_review(reviews[0])
    store.put_insights(
        as_of.date().isoformat(), json.loads((company / "insights.json").read_text())["cards"]
    )
    store.put_user("demo-lead", "sales.lead@example.com", "lead")

    zone = ZoneInfo(time_zone)
    day = as_of.date()
    at = lambda h, m: datetime.combine(day, time(h, m), tzinfo=zone).astimezone(UTC)  # noqa: E731
    rec = Recording(at(6, 45))
    config = SlackConfig(
        team_id=TEAM,
        bot_user="U0BOT",
        post_to={"review": CHANNEL, "findings": CHANNEL, "leads": CHANNEL},
        people={LEAD: "demo-lead"},
    )
    db = AskDatabase(company / "marts")
    clock = lambda: rec.now  # noqa: E731
    worker = Worker(
        adapter=SlackAdapter(rec, config.bot_user),
        state=SlackState(table, org, clock),
        config=config,
        store=store,
        approvals=Approvals(store, clock),
        ask=lambda q: (
            {"answered": True, **(ask_rules.answer(db, q) or {})}
            if ask_rules.match(q)
            else {"answered": False, "source": "none", "text": "Not a reviewed question."}
        ),
        stage2=None,  # models are off in the demo, so chime-in stays quiet
    )
    try:
        post_scheduled(worker, "findings")
        rec.now = at(8, 0)
        post_scheduled(worker, "review")
        rec.now = at(9, 20)
        post_scheduled(worker, "leads")
        rec.now = at(10, 12)
        q_ts = f"{rec.now.timestamp():.6f}"
        worker.handle(
            Incoming(
                kind="mention",
                team=TEAM,
                channel=CHANNEL,
                user=LEAD,
                ts=q_ts,
                text=f"<@U0BOT> {QUESTION}",
                event_id="demo-question",
            )
        )
        rec.now = at(10, 30)
        first = next(
            (c for c in rec.calls if blocks.APPROVE in json.dumps(c.get("blocks", []))), None
        )
        if first:
            action_id = next(
                e["value"] for b in first["blocks"] if b["type"] == "actions" for e in b["elements"]
            )
            worker.handle(
                Incoming(
                    kind="action",
                    team=TEAM,
                    channel=CHANNEL,
                    user=LEAD,
                    ts=first["ts"],
                    action=blocks.APPROVE,
                    value=action_id,
                    event_id="demo-approve",
                )
            )
    finally:
        db.close()
    question = {
        "ts": q_ts,
        "persona": "Sales lead",
        "icon": "",
        "person": True,
        "text": f"@Scope {QUESTION}",
        "blocks": [],
    }
    return {
        "as_of": day.isoformat(),
        "time_zone": time_zone,
        "channel": "#sales",
        "models": "off",
        "note": "What Scope's Slack worker sent for this company, recorded instead of sent. "
        "Models are off, so chime-in stays quiet and answers come from reviewed questions.",
        "methods": sorted({c["method"] for c in rec.calls}),
        "messages": channel_view(rec.calls, question),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path, default=Path("dist/demo"))
    args = parser.parse_args()
    mock, table = _demo_table()
    try:
        for entry in json.loads((args.demo / "companies.json").read_text()):
            company = args.demo / entry["org_id"]
            snapshot = json.loads((company / "snapshot.json").read_text())
            as_of = datetime.fromisoformat(snapshot["as_of"]).replace(tzinfo=UTC)
            out = company_slack(company, as_of, entry["time_zone"], table)
            (company / "slack.json").write_text(json.dumps(out, indent=2, default=str) + "\n")
            print(f"{entry['org_id']}: {len(out['messages'])} Slack messages")
    finally:
        mock.stop()


if __name__ == "__main__":
    main()
