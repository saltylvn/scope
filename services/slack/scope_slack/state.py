"""Short-lived Slack state in the operational table (design §10, "Data handling").

    pk          sk                                         expires
    ORG#<org>   SLACK#EVENT#<event id>                     1 day    each event handled once
    ORG#<org>   SLACK#THREAD#<channel>#<thread ts>         24 hours thread context (last 10)
    ORG#<org>   SLACK#CAP#<channel>#<yyyy-mm-dd>           8 days   unprompted replies today
    ORG#<org>   SLACK#MUTE#<channel>#<topic>               7 days   "not helpful" mutes
    ORG#<org>   SLACK#POST#<channel>#<ts>                  8 days   what a Scope post was about
    ORG#<org>   SLACK#APPROVAL#<action id>                 30 days  where its Slack message is

Every item carries `expires_at`, the table's time-to-live attribute, so nothing about a
conversation is kept longer than it is useful. Thread context is what Slack pushed to Scope;
Scope never fetches history.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from botocore.exceptions import ClientError

DAY = timedelta(days=1)
THREAD_KEEP = 10


def _conditional_failed(exc: ClientError) -> bool:
    return exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException"


class SlackState:
    def __init__(
        self, table: Any, org_id: str, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    ):
        self.table = table
        self.pk = f"ORG#{org_id}"
        self.clock = clock

    def _exp(self, keep: timedelta) -> int:
        return int((self.clock() + keep).timestamp())

    def _get(self, sk: str) -> dict[str, Any] | None:
        item = self.table.get_item(Key={"pk": self.pk, "sk": sk}).get("Item")
        if item and int(item.get("expires_at", 0)) < int(self.clock().timestamp()):
            return None  # time-to-live deletes lazily; treat an expired item as gone
        return item

    # ------------------------------------------------------------------ events

    def first_time(self, event_id: str) -> bool:
        """True the first time an event id is seen. Slack retries a delivery it thinks failed;
        a retried or replayed event is handled once."""
        if not event_id:
            return True
        try:
            self.table.put_item(
                Item={"pk": self.pk, "sk": f"SLACK#EVENT#{event_id}", "expires_at": self._exp(DAY)},
                ConditionExpression="attribute_not_exists(sk)",
            )
        except ClientError as exc:
            if _conditional_failed(exc):
                return False
            raise
        return True

    # ------------------------------------------------------------------ threads

    def thread(self, channel: str, thread_ts: str) -> dict[str, Any]:
        return self._get(f"SLACK#THREAD#{channel}#{thread_ts}") or {"messages": [], "chimed": False}

    def remember(self, channel: str, thread_ts: str, user: str, text: str) -> None:
        t = self.thread(channel, thread_ts)
        messages = [*t.get("messages", []), {"user": user, "text": text[:500]}][-THREAD_KEEP:]
        self.table.put_item(
            Item={
                "pk": self.pk,
                "sk": f"SLACK#THREAD#{channel}#{thread_ts}",
                "messages": messages,
                "chimed": bool(t.get("chimed")),
                "expires_at": self._exp(DAY),
            }
        )

    def take_thread(self, channel: str, thread_ts: str) -> bool:
        """Claim this thread's one unprompted reply. False if Scope already chimed in."""
        try:
            self.table.update_item(
                Key={"pk": self.pk, "sk": f"SLACK#THREAD#{channel}#{thread_ts}"},
                UpdateExpression="SET chimed = :t, expires_at = :exp",
                ConditionExpression="attribute_not_exists(chimed) OR chimed = :f",
                ExpressionAttributeValues={":t": True, ":f": False, ":exp": self._exp(DAY)},
            )
        except ClientError as exc:
            if _conditional_failed(exc):
                return False
            raise
        return True

    # ------------------------------------------------------------------ caps and mutes

    def take_daily(self, channel: str, cap: int) -> bool:
        """One unprompted reply from today's per-channel allowance."""
        if cap <= 0:
            return False
        day = self.clock().astimezone(UTC)
        try:
            self.table.update_item(
                Key={"pk": self.pk, "sk": f"SLACK#CAP#{channel}#{day:%Y-%m-%d}"},
                UpdateExpression="ADD used :one SET expires_at = :exp",
                ConditionExpression="attribute_not_exists(used) OR used < :cap",
                ExpressionAttributeValues={":one": 1, ":cap": cap, ":exp": self._exp(8 * DAY)},
            )
        except ClientError as exc:
            if _conditional_failed(exc):
                return False
            raise
        return True

    def mute(self, channel: str, topic: str, days: int = 7) -> None:
        self.table.put_item(
            Item={
                "pk": self.pk,
                "sk": f"SLACK#MUTE#{channel}#{topic}",
                "expires_at": self._exp(days * DAY),
            }
        )

    def muted(self, channel: str, topic: str) -> bool:
        return self._get(f"SLACK#MUTE#{channel}#{topic}") is not None

    # ------------------------------------------------------------------ posts

    def remember_post(self, channel: str, ts: str, topic: str, kind: str) -> None:
        self.table.put_item(
            Item={
                "pk": self.pk,
                "sk": f"SLACK#POST#{channel}#{ts}",
                "topic": topic,
                "kind": kind,
                "expires_at": self._exp(8 * DAY),
            }
        )

    def post(self, channel: str, ts: str) -> dict[str, Any] | None:
        return self._get(f"SLACK#POST#{channel}#{ts}")

    def remember_approval(self, action_id: str, channel: str, ts: str) -> None:
        self.table.put_item(
            Item={
                "pk": self.pk,
                "sk": f"SLACK#APPROVAL#{action_id}",
                "channel": channel,
                "ts": ts,
                "expires_at": self._exp(30 * DAY),
            }
        )

    def approval_message(self, action_id: str) -> dict[str, Any] | None:
        return self._get(f"SLACK#APPROVAL#{action_id}")
