"""Chime-in (build plan 7.7, design §10): the feature most likely to annoy people, so it is
conservative by design. Every rule below is a separate early return with its reason, so a test
covers each and the decision log can say why Scope stayed quiet.

1. Off by default; on per channel.
2. Stage 1 (rules, free): the message names a known client, deal or metric, and Scope holds an
   open insight about it.
3. The topic is not muted in this channel ("not helpful" mutes it for a week).
4. Scope has not already chimed in on this thread (at most one unprompted reply per thread).
5. Stage 2 (small model): a reply would help, with confidence at or above the threshold.
6. The channel's daily cap has room.
Replies go in the thread, never the main channel.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .adapter import Incoming
from .config import ChannelConfig
from .state import SlackState

NOT_HELPFUL = frozenset({"-1", "thumbsdown", "no_entry_sign", "x"})


@dataclass(frozen=True)
class Topic:
    key: str  # stable id, used for mutes: "client:182", "metric:stale_deals"
    names: tuple[str, ...]  # what people write: "Jessup Residence", "stale deals"
    insight: str  # what Scope knows, in plain words; stage 2 may only use this


@dataclass(frozen=True)
class Decision:
    reply: bool
    reason: str
    topic: Topic | None = None
    text: str = ""


Stage2 = Callable[[str, Topic], dict[str, Any]]


def _mentions(text: str, name: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(name.lower())}(?![\w])", text.lower()) is not None


def stage1(text: str, topics: list[Topic]) -> Topic | None:
    """The topic with the longest name mentioned in the message, if any."""
    best: tuple[int, Topic] | None = None
    for t in topics:
        for name in t.names:
            if name and _mentions(text, name) and (best is None or len(name) > best[0]):
                best = (len(name), t)
    return best[1] if best else None


def decide(
    msg: Incoming,
    channel: ChannelConfig,
    state: SlackState,
    topics: list[Topic],
    stage2: Stage2 | None,
    threshold: float = 0.7,
) -> Decision:
    if msg.kind != "message":
        return Decision(False, "only plain channel messages can trigger chime-in")
    if not channel.chime_in:
        return Decision(False, "chime-in is off in this channel")
    topic = stage1(msg.text, topics)
    if topic is None:
        return Decision(False, "stage 1: nothing Scope holds an insight about")
    if state.muted(msg.channel, topic.key):
        return Decision(False, "topic muted here after a 'not helpful'", topic)
    if state.thread(msg.channel, msg.thread).get("chimed"):
        return Decision(False, "already replied once in this thread", topic)
    if stage2 is None:
        return Decision(False, "stage 2 needs the model, and models are off", topic)
    judged = stage2(msg.text, topic)
    if not judged.get("helpful") or float(judged.get("confidence", 0)) < threshold:
        return Decision(False, "stage 2: a reply would not help enough", topic)
    if not state.take_daily(msg.channel, channel.daily_cap):
        return Decision(False, "daily cap reached for this channel", topic)
    if not state.take_thread(msg.channel, msg.thread):
        return Decision(False, "already replied once in this thread", topic)
    return Decision(True, "helpful", topic, str(judged["reply"]))
