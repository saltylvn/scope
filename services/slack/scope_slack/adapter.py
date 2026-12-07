"""The chat seam (design §10): everything Scope says or hears in chat goes through a
`ChatAdapter`, so Microsoft Teams or Google Chat can be added as a second implementation.

`Incoming` is what an adapter turns a platform event into. The worker only ever sees `Incoming`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Kind = Literal["mention", "message", "action", "reaction"]


@dataclass(frozen=True)
class Persona:
    """The name and icon an agent posts under (one app, several personas)."""

    name: str
    icon_emoji: str = ":large_orange_diamond:"


@dataclass(frozen=True)
class Incoming:
    kind: Kind
    team: str
    channel: str
    user: str
    ts: str
    text: str = ""
    thread_ts: str | None = None
    event_id: str = ""
    # Buttons: which button and the value it carried. Reactions: the emoji and the message ts.
    action: str = ""
    value: str = ""
    response_url: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def thread(self) -> str:
        """Replies always go in a thread: the message's thread, or start one under it."""
        return self.thread_ts or self.ts


class ChatAdapter(Protocol):
    def post(self, channel: str, text: str, blocks: list[dict], persona: Persona) -> str: ...

    def reply(
        self, channel: str, thread_ts: str, text: str, blocks: list[dict], persona: Persona
    ) -> str: ...

    def ask_approval(self, channel: str, action: dict[str, Any], persona: Persona) -> str: ...

    def update(self, channel: str, ts: str, text: str, blocks: list[dict]) -> None: ...

    def tell(self, channel: str, user: str, text: str) -> None:
        """A note only that person sees."""
        ...

    def on_message(self, payload: dict[str, Any]) -> Incoming | None: ...
