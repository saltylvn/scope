"""A deployment's Slack settings (build plan 7.4, 7.7), stored in the org's settings item under
`slack` and validated here. Missing means Slack is off; every channel starts with chime-in off.

    slack:
      team_id: T0123                 # the one workspace this deployment answers
      bot_user: U0BOT                # Scope's own user id, so it never answers itself
      post_to: {review: C1, findings: C1, leads: C2}
      channels: {C1: {chime_in: true, daily_cap: 3}}
      people: {U0ABC: <Cognito sub>} # whose button presses count, and with which role
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PostKind = Literal["review", "findings", "leads"]
SLACK_ID = r"^[A-Z0-9]{2,20}$"


class ChannelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    chime_in: bool = False
    daily_cap: int = Field(default=3, ge=0, le=20)


class SlackConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    team_id: str = Field(pattern=SLACK_ID)
    bot_user: str = Field(default="", pattern=r"^([A-Z0-9]{2,20})?$")
    post_to: dict[PostKind, str] = Field(default_factory=dict)
    channels: dict[str, ChannelConfig] = Field(default_factory=dict)
    people: dict[str, str] = Field(default_factory=dict)
    confidence: float = Field(default=0.7, ge=0.5, le=1.0)

    def channel(self, channel_id: str) -> ChannelConfig:
        return self.channels.get(channel_id, ChannelConfig())

    @classmethod
    def from_settings(cls, stored: dict[str, Any]) -> SlackConfig | None:
        raw = stored.get("slack")
        return cls.model_validate(raw) if raw else None
