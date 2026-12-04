"""The Slack implementation of `ChatAdapter` (build plan 7.1, 7.3).

Only three Web API methods can be called, all of them writes of Scope's own messages:
`chat.postMessage`, `chat.postEphemeral` and `chat.update`. Anything else, including
`conversations.history` and `conversations.replies` (rate-limited for apps outside the
Marketplace, risk R1), raises before a request is made.

Personas (7.3): each agent posts under its own name and icon with `username` and `icon_emoji`,
which need the `chat:write.customize` scope (checked 2026-12-04 in Slack's scope docs).
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from typing import Any

from . import blocks
from .adapter import Incoming, Persona

API = "https://slack.com/api/"
ALLOWED_METHODS = frozenset({"chat.postMessage", "chat.postEphemeral", "chat.update"})

Transport = Callable[[str, dict[str, Any]], dict[str, Any]]


class SlackError(RuntimeError):
    """Slack answered `ok: false`. The message carries Slack's error code."""


def https_transport(token: str, timeout: float = 5.0) -> Transport:
    """POST JSON to slack.com with the bot token. The only host this module talks to."""

    def send(method: str, payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(  # noqa: S310 (fixed https host)
            API + method,
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return json.loads(resp.read())

    return send


class SlackAdapter:
    def __init__(self, transport: Transport, bot_user: str = ""):
        self._send = transport
        self.bot_user = bot_user

    def _call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        if method not in ALLOWED_METHODS:
            raise PermissionError(
                f"Scope does not call {method}; allowed: {sorted(ALLOWED_METHODS)}"
            )
        out = self._send(method, payload)
        if not out.get("ok"):
            raise SlackError(str(out.get("error", "unknown error")))
        return out

    @staticmethod
    def _who(persona: Persona) -> dict[str, str]:
        return {"username": persona.name, "icon_emoji": persona.icon_emoji}

    def post(self, channel: str, text: str, blocks_: list[dict], persona: Persona) -> str:
        out = self._call(
            "chat.postMessage",
            {"channel": channel, "text": text, "blocks": blocks_, **self._who(persona)},
        )
        return str(out["ts"])

    def reply(
        self, channel: str, thread_ts: str, text: str, blocks_: list[dict], persona: Persona
    ) -> str:
        out = self._call(
            "chat.postMessage",
            {
                "channel": channel,
                "thread_ts": thread_ts,
                "text": text,
                "blocks": blocks_,
                **self._who(persona),
            },
        )
        return str(out["ts"])

    def ask_approval(self, channel: str, action: dict[str, Any], persona: Persona) -> str:
        text, blocks_ = blocks.approval(action)
        return self.post(channel, text, blocks_, persona)

    def update(self, channel: str, ts: str, text: str, blocks_: list[dict]) -> None:
        self._call("chat.update", {"channel": channel, "ts": ts, "text": text, "blocks": blocks_})

    def tell(self, channel: str, user: str, text: str) -> None:
        self._call("chat.postEphemeral", {"channel": channel, "user": user, "text": text})

    # ------------------------------------------------------------------ incoming

    def on_message(self, payload: dict[str, Any]) -> Incoming | None:
        """Turn an Events API callback or an interactivity payload into `Incoming`. Messages
        from bots (Scope included) are ignored, so Scope never answers itself."""
        if payload.get("type") == "block_actions":
            act = (payload.get("actions") or [{}])[0]
            container = payload.get("container") or {}
            message = payload.get("message") or {}
            return Incoming(
                kind="action",
                team=(payload.get("team") or {}).get("id", ""),
                channel=(payload.get("channel") or {}).get("id", container.get("channel_id", "")),
                user=(payload.get("user") or {}).get("id", ""),
                ts=container.get("message_ts", message.get("ts", "")),
                thread_ts=message.get("thread_ts"),
                action=act.get("action_id", ""),
                value=act.get("value", ""),
                event_id=f"action:{payload.get('trigger_id', '')}",
            )
        if payload.get("type") != "event_callback":
            return None
        ev = payload.get("event") or {}
        common = {
            "team": payload.get("team_id", ""),
            "event_id": payload.get("event_id", ""),
        }
        etype = ev.get("type")
        if etype == "reaction_added":
            item = ev.get("item") or {}
            return Incoming(
                kind="reaction",
                channel=item.get("channel", ""),
                user=ev.get("user", ""),
                ts=item.get("ts", ""),
                action=ev.get("reaction", ""),
                extra={"item_user": ev.get("item_user", "")},
                **common,
            )
        if (
            ev.get("bot_id")
            or ev.get("subtype")
            or (self.bot_user and ev.get("user") == self.bot_user)
        ):
            return None
        if etype not in ("app_mention", "message"):
            return None
        return Incoming(
            kind="mention" if etype == "app_mention" else "message",
            channel=ev.get("channel", ""),
            user=ev.get("user", ""),
            ts=ev.get("ts", ""),
            thread_ts=ev.get("thread_ts"),
            text=ev.get("text", ""),
            **common,
        )
