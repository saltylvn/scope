"""Org settings that change how insights are computed (build plan 4.1, 4.3).

One shape, validated in one place: the API checks what the owner enters, the pipeline reads it
back from the operational table, and the demo uses the defaults with each company's own time
zone. Anything missing falls back to a default, so a new deployment works before anyone opens
Settings.
"""

from __future__ import annotations

import re
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DEFAULT_TIME_ZONE = "America/Los_Angeles"
CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def minutes_of(clock: str) -> int:
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


class LeadResponse(BaseModel):
    """Speed-to-lead (design §8): how fast a new lead should hear back, counted in business
    hours only, so a lead that arrives at 6 pm on a Friday is not "slow" by Monday 9:05."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target_minutes: int = Field(default=60, ge=5, le=24 * 60)
    business_days: tuple[int, ...] = (1, 2, 3, 4, 5)  # ISO weekdays, Monday = 1
    day_start: str = "09:00"
    day_end: str = "17:00"

    @field_validator("business_days")
    @classmethod
    def _days(cls, days: tuple[int, ...]) -> tuple[int, ...]:
        if not days or any(d < 1 or d > 7 for d in days) or len(set(days)) != len(days):
            raise ValueError("business days are distinct ISO weekdays, 1 (Monday) to 7")
        return tuple(sorted(days))

    @field_validator("day_start", "day_end")
    @classmethod
    def _clock(cls, value: str) -> str:
        if not CLOCK.match(value):
            raise ValueError("times are HH:MM on a 24-hour clock")
        return value

    @model_validator(mode="after")
    def _order(self) -> LeadResponse:
        if minutes_of(self.day_end) <= minutes_of(self.day_start):
            raise ValueError("the working day must end after it starts")
        return self


class OrgSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    time_zone: str = DEFAULT_TIME_ZONE
    lead_response: LeadResponse = LeadResponse()

    @field_validator("time_zone")
    @classmethod
    def _zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"unknown time zone {value!r}") from e
        return value

    @classmethod
    def from_store(
        cls, stored: dict[str, Any], default_time_zone: str | None = None
    ) -> OrgSettings:
        """The settings item from the operational table, with defaults for anything unset."""
        known = {k: stored[k] for k in ("time_zone", "lead_response") if k in stored}
        if "time_zone" not in known and default_time_zone:
            known["time_zone"] = default_time_zone
        if isinstance(known.get("lead_response"), dict):
            lr = dict(known["lead_response"])
            # DynamoDB returns numbers as Decimal and lists as lists
            if "target_minutes" in lr:
                lr["target_minutes"] = int(lr["target_minutes"])
            if "business_days" in lr:
                lr["business_days"] = tuple(int(d) for d in lr["business_days"])
            known["lead_response"] = lr
        return cls.model_validate(known)


class GoalInput(BaseModel):
    """A company-wide goal the owner or a lead enters in Settings (task 4.1). Per-person goals
    (owner_id) are a later step; the metric catalogue already reads the company-wide one."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    period: str = Field(pattern=r"^20\d\d-Q[1-4]$")
    metric: Literal["won_revenue"] = "won_revenue"
    target: float = Field(gt=0, le=1_000_000_000)
