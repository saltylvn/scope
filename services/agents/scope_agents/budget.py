"""The monthly model-spend budget (build plan 5.2, design 9.5 layers 2 and 3).

One DynamoDB item per month holds `committed`: settled spend plus open reservations, in
micro-dollars (whole numbers, so no float drift). Before every model call the caller reserves
the call's worst case (estimated input plus `max_tokens` of output, at list price). The
reservation is one conditional update, `committed <= limit - cost`, so two Lambdas racing for
the last cents cannot both win. After the call the reservation is settled to actual usage.

A call that would cross the budget is never made: `reserve` raises `BudgetExhausted` and the
runner falls back to rule-based output (design 9.5). Crossing 80% fires the alert callback once
per month.

Key: pk = `DEPLOYMENT#BUDGET`, sk = `MONTH#<yyyy-mm>`. The budget is per deployment, not per
org, because it caps the AWS bill of the account the deployment runs in.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from botocore.exceptions import ClientError

MICRO = 1_000_000
ALERT_AT = 0.8
PK = "DEPLOYMENT#BUDGET"


class BudgetExhausted(RuntimeError):
    """The call's worst case does not fit in what is left of this month's budget."""


def to_micro(usd: float) -> int:
    return math.ceil(usd * MICRO)


@dataclass(frozen=True)
class Reservation:
    month: str
    micro: int


@dataclass(frozen=True)
class BudgetState:
    month: str
    limit_usd: float
    committed_usd: float
    spent_usd: float
    calls: int
    alerted: bool

    @property
    def share(self) -> float:
        return self.committed_usd / self.limit_usd if self.limit_usd else 1.0


def _conditional_failed(exc: ClientError) -> bool:
    return exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException"


class Budget:
    def __init__(
        self,
        table: Any,
        limit_usd: float,
        *,
        on_alert: Callable[[BudgetState], None] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        if limit_usd < 0:
            raise ValueError("the budget cannot be negative")
        self.table = table
        self.limit_micro = to_micro(limit_usd)
        self.on_alert = on_alert
        self.clock = clock

    def _month(self) -> str:
        return self.clock().astimezone(UTC).strftime("%Y-%m")

    def _key(self, month: str) -> dict[str, str]:
        return {"pk": PK, "sk": f"MONTH#{month}"}

    def reserve(self, usd: float) -> Reservation:
        """Hold `usd` against this month, or raise `BudgetExhausted` without holding anything."""
        micro = to_micro(usd)
        month = self._month()
        cap = self.limit_micro - micro
        if cap < 0:
            raise BudgetExhausted(f"one call's worst case (${usd:.6f}) exceeds the whole budget")
        try:
            out = self.table.update_item(
                Key=self._key(month),
                UpdateExpression="ADD committed :m, calls :one SET limit_micro = :limit",
                ConditionExpression="attribute_not_exists(committed) OR committed <= :cap",
                ExpressionAttributeValues={
                    ":m": micro,
                    ":one": 1,
                    ":cap": cap,
                    ":limit": self.limit_micro,
                },
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            if _conditional_failed(exc):
                raise BudgetExhausted(
                    f"the {month} model budget of ${self.limit_micro / MICRO:.2f} is used up"
                ) from exc
            raise
        committed = int(out["Attributes"]["committed"])
        if committed >= ALERT_AT * self.limit_micro:
            self._alert_once(month)
        return Reservation(month, micro)

    def settle(self, reservation: Reservation, actual_usd: float) -> None:
        """Replace a reservation with what the call really cost (never more than reserved, since
        output is capped by `max_tokens`; if a provider reports more, the extra still counts)."""
        actual = to_micro(actual_usd)
        self.table.update_item(
            Key=self._key(reservation.month),
            UpdateExpression="ADD committed :delta, spent :actual",
            ExpressionAttributeValues={":delta": actual - reservation.micro, ":actual": actual},
        )

    def release(self, reservation: Reservation) -> None:
        """A call that failed before the model answered costs nothing."""
        self.settle(reservation, 0.0)

    def _alert_once(self, month: str) -> None:
        try:
            self.table.update_item(
                Key=self._key(month),
                UpdateExpression="SET alerted = :t",
                ConditionExpression="attribute_not_exists(alerted)",
                ExpressionAttributeValues={":t": True},
            )
        except ClientError as exc:
            if _conditional_failed(exc):
                return
            raise
        if self.on_alert:
            self.on_alert(self.state(month))

    def state(self, month: str | None = None) -> BudgetState:
        month = month or self._month()
        item = self.table.get_item(Key=self._key(month)).get("Item") or {}
        return BudgetState(
            month=month,
            limit_usd=self.limit_micro / MICRO,
            committed_usd=int(item.get("committed", 0)) / MICRO,
            spent_usd=int(item.get("spent", 0)) / MICRO,
            calls=int(item.get("calls", 0)),
            alerted=bool(item.get("alerted", False)),
        )
