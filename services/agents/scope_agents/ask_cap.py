"""The daily cap on model-answered questions (build plan 6.4, design 9.5 layer 4).

Reviewed questions are answered by rules and never count. A question that needs the Analyst
model takes one slot from a single counter per UTC day, shared by every visitor. When the day's
slots are gone, the caller shows worked examples instead of calling the model.

One conditional DynamoDB update per question: `ADD used 1` only while `used < limit`. Two
visitors cannot both take the last slot, and a refused question writes nothing.
Key: pk = `DEPLOYMENT#ASKCAP`, sk = `DAY#<yyyy-mm-dd>`; the item expires after 8 days (the
table's `expires_at` time-to-live).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from botocore.exceptions import ClientError

PK = "DEPLOYMENT#ASKCAP"
KEEP_DAYS = 8


class AskCap:
    def __init__(
        self,
        table: Any,
        per_day: int,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        if per_day < 0:
            raise ValueError("the daily cap cannot be negative")
        self.table = table
        self.per_day = int(per_day)
        self.clock = clock

    def _day(self) -> datetime:
        return self.clock().astimezone(UTC)

    def take(self) -> bool:
        """Take one slot for today. False when today's slots are used up (nothing written)."""
        if self.per_day == 0:
            return False
        day = self._day()
        expires = int((day + timedelta(days=KEEP_DAYS)).timestamp())
        try:
            self.table.update_item(
                Key={"pk": PK, "sk": f"DAY#{day:%Y-%m-%d}"},
                UpdateExpression="ADD used :one SET expires_at = if_not_exists(expires_at, :exp)",
                ConditionExpression="attribute_not_exists(used) OR used < :limit",
                ExpressionAttributeValues={":one": 1, ":limit": self.per_day, ":exp": expires},
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise
        return True

    def used_today(self) -> int:
        day = self._day()
        item = self.table.get_item(Key={"pk": PK, "sk": f"DAY#{day:%Y-%m-%d}"}).get("Item")
        return int(item["used"]) if item else 0
