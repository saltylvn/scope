"""The Slack worker (build plan 7.4–7.7): takes queued events off SQS and acts on them.

- A mention goes to the Analyst (`ask`), and the answer is posted in the thread (7.5).
- An Approve or Reject button goes to the approval queue, as the person mapped to that Slack
  user; only a lead or the owner can decide (7.6). The message is then updated, and the same
  decision shows on the Approvals screen because both read the same store.
- A plain message goes through the chime-in rules (7.7).
- A "not helpful" reaction on a Scope reply mutes that topic in that channel for a week.
- A scheduled item posts the Monday review, nightly findings or lead alerts (7.4).

Every event is handled once (Slack retries deliveries). Nothing here reads channel history.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from . import blocks
from .adapter import ChatAdapter, Incoming, Persona
from .chime import NOT_HELPFUL, Stage2, decide
from .config import SlackConfig
from .state import SlackState
from .topics import topics as build_topics

ANALYST = Persona("Scope Analyst", ":bar_chart:")
APPROVALS = Persona("Scope Approvals", ":white_check_mark:")
DECIDERS = frozenset({"owner", "lead"})
MENTION = re.compile(r"<@[A-Z0-9]+(\|[^>]*)?>")

PERSONAS: dict[str, Persona] = {
    "analyst": ANALYST,
    "briefing": Persona("Scope Briefing", ":newspaper:"),
    "pipeline_hygiene": Persona("Scope Pipeline", ":broom:"),
    "lead_watch": Persona("Scope Pipeline", ":stopwatch:"),
    "client_watch": Persona("Scope Briefing", ":handshake:"),
    "chime_in": Persona("Scope", ":large_orange_diamond:"),
}


def persona(agent_id: str) -> Persona:
    return PERSONAS.get(agent_id, Persona("Scope"))


@dataclass
class Worker:
    adapter: ChatAdapter
    state: SlackState
    config: SlackConfig
    store: Any  # OpsStore: settings, users, insights, reviews, actions
    approvals: Any  # scope_agents.actions.Approvals
    ask: Callable[[str], dict[str, Any]]
    stage2: Stage2 | None = None
    log: list[dict[str, Any]] = field(default_factory=list)

    # ------------------------------------------------------------------ entry

    def handle(self, msg: Incoming) -> str:
        """Act on one event. Returns what happened, for the log and the tests."""
        if msg.team != self.config.team_id:
            return self._note(msg, "ignored: another workspace")
        if not self.state.first_time(msg.event_id):
            return self._note(msg, "ignored: already handled")
        if msg.kind == "mention":
            return self._mention(msg)
        if msg.kind == "action":
            return self._action(msg)
        if msg.kind == "reaction":
            return self._reaction(msg)
        return self._message(msg)

    def _note(self, msg: Incoming, what: str) -> str:
        self.log.append({"kind": msg.kind, "channel": msg.channel, "ts": msg.ts, "what": what})
        return what

    # ------------------------------------------------------------------ 7.5 mentions

    def _mention(self, msg: Incoming) -> str:
        question = MENTION.sub("", msg.text).strip()
        self.state.remember(msg.channel, msg.thread, msg.user, msg.text)
        result = self.ask(question)
        text, blocks_ = blocks.answer(result)
        ts = self.adapter.reply(msg.channel, msg.thread, text, blocks_, ANALYST)
        self.state.remember_post(msg.channel, ts, f"ask:{result.get('rule', 'model')}", "answer")
        return self._note(msg, f"answered ({result.get('source', 'none')})")

    # ------------------------------------------------------------------ 7.6 approvals

    def _action(self, msg: Incoming) -> str:
        if msg.action not in (blocks.APPROVE, blocks.REJECT):
            return self._note(msg, "ignored: unknown button")
        sub = self.config.people.get(msg.user)
        user = self.store.user(sub) if sub else None
        if not user or user.get("role") not in DECIDERS:
            self.adapter.tell(
                msg.channel,
                msg.user,
                "Only a lead or the owner can decide this. Ask one of them, or open Approvals "
                "in Scope.",
            )
            return self._note(msg, "refused: not a lead or owner")
        actor = f"slack:{user.get('email', sub)}"
        try:
            if msg.action == blocks.APPROVE:
                action = self.approvals.approve(msg.value, actor, "approved in Slack")
            else:
                action = self.approvals.reject(msg.value, actor, "rejected in Slack")
        except Exception as exc:  # noqa: BLE001 (ActionError carries the reason to show)
            self.adapter.tell(msg.channel, msg.user, str(exc))
            current = self.approvals.get(msg.value)
            if current["status"] != "pending":
                self.adapter.update(msg.channel, msg.ts, *blocks.decided(current))
            return self._note(msg, f"refused: {exc}")
        self.adapter.update(msg.channel, msg.ts, *blocks.decided(action))
        return self._note(msg, action["status"])

    def ask_for_approval(self, channel: str, action: dict[str, Any]) -> str:
        ts = self.adapter.ask_approval(channel, action, APPROVALS)
        self.state.remember_approval(action["id"], channel, ts)
        return ts

    def sync_decision(self, action: dict[str, Any]) -> bool:
        """Called after a decision in the app: the Slack message loses its buttons."""
        where = self.state.approval_message(action["id"])
        if not where or action["status"] == "pending":
            return False
        self.adapter.update(where["channel"], where["ts"], *blocks.decided(action))
        return True

    # ------------------------------------------------------------------ 7.7 chime-in

    def _message(self, msg: Incoming) -> str:
        self.state.remember(msg.channel, msg.thread, msg.user, msg.text)
        insights = self.store.insights() or {}
        known = build_topics(insights.get("cards", []), self.approvals.queue("pending"))
        d = decide(
            msg,
            self.config.channel(msg.channel),
            self.state,
            known,
            self.stage2,
            self.config.confidence,
        )
        if not d.reply or d.topic is None:
            return self._note(msg, f"quiet: {d.reason}")
        ts = self.adapter.reply(
            msg.channel,
            msg.thread,
            d.text,
            [blocks._section(blocks.escape(d.text))],
            persona("chime_in"),
        )
        self.state.remember_post(msg.channel, ts, d.topic.key, "chime")
        self.store.audit(
            "slack.chime", "agent:chime_in", {"channel": msg.channel, "topic": d.topic.key}
        )
        return self._note(msg, f"chimed in on {d.topic.key}")

    def _reaction(self, msg: Incoming) -> str:
        if msg.action not in NOT_HELPFUL:
            return self._note(msg, "ignored: not a 'not helpful' reaction")
        post = self.state.post(msg.channel, msg.ts)
        if not post or post.get("kind") != "chime":
            return self._note(msg, "ignored: not one of Scope's chime-ins")
        self.state.mute(msg.channel, post["topic"])
        self.store.audit(
            "slack.not_helpful",
            f"slack:{msg.user}",
            {"channel": msg.channel, "topic": post["topic"]},
        )
        return self._note(msg, f"muted {post['topic']} for a week")
