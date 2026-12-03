"""Agent definitions (build plan 5.3, design 9.1).

An agent is a YAML file in `services/agents/definitions/`, not custom code. The shared runner
loads a definition and executes it; a definition file plus, at most, a rule fallback in
`library.py` is all it takes to add an agent.

`mode` says honestly what the definition is: `agent` runs the Strands tool loop with a model;
`rules` runs only the rule-based logic and never calls a model (cheaper, and enough when the
output is a list of records). Both keep the same run history, approvals and hours-saved
accounting.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .actions import LOW_RISK, ActionKind

DEFINITIONS_DIR = Path(__file__).resolve().parents[1] / "definitions"
Autonomy = Literal["suggest", "act_with_approval", "act_automatically"]
# The same tiers as models.Tier; repeated so the API can read definitions without Strands.
Tier = Literal["small", "main"]


class Trigger(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["schedule", "event", "mention"]
    # Five-field cron in the org's time zone, for schedules.
    cron: str | None = Field(default=None, pattern=r"^(\S+\s){4}\S+$")
    event: str | None = None
    description: str

    @model_validator(mode="after")
    def _shape(self) -> Trigger:
        if self.kind == "schedule" and not self.cron:
            raise ValueError("a schedule trigger needs a cron")
        if self.kind == "event" and not self.event:
            raise ValueError("an event trigger needs an event name")
        return self


class Setting(BaseModel):
    """A plain-language option the client can change in the app (design 9.1)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str
    value: int | float | str | bool
    help: str = ""


class AgentDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str
    persona: str
    purpose: str
    trigger: Trigger
    mode: Literal["agent", "rules"] = "agent"
    tools: tuple[str, ...] = ()
    # Outside MCP servers (by the name in the client's settings) whose allowed tools this agent
    # may use (5.12). None by default; a server must also be on the deployment's allowlist.
    mcp_servers: tuple[str, ...] = ()
    autonomy: Autonomy = "act_with_approval"
    action_kinds: tuple[ActionKind, ...] = ()
    settings: dict[str, Setting] = Field(default_factory=dict)
    minutes_saved_per_action: float = Field(ge=0, le=240)
    model_tier: Tier = "small"
    max_steps: int = Field(default=6, ge=1, le=20)
    instructions: str = ""
    task: str = ""
    enabled_by_default: bool = True

    @model_validator(mode="after")
    def _rules(self) -> AgentDefinition:
        if self.autonomy == "suggest" and "propose_action" in self.tools:
            raise ValueError("a 'suggest' agent only reports; it cannot list propose_action")
        if self.action_kinds and self.autonomy == "suggest":
            raise ValueError("a 'suggest' agent proposes no actions")
        if self.autonomy == "act_automatically" and set(self.action_kinds) - LOW_RISK:
            risky = sorted(set(self.action_kinds) - LOW_RISK)
            raise ValueError(f"act_automatically is only for low-risk kinds, not {risky}")
        if self.mcp_servers and self.mode != "agent":
            raise ValueError("only a model-run agent can use outside MCP tools")
        if self.mode == "agent" and not (self.instructions and self.task):
            raise ValueError("a model-run agent needs instructions and a task")
        return self

    def setting(self, key: str, overrides: dict | None = None):
        if overrides and key in overrides:
            return overrides[key]
        return self.settings[key].value


def load_definition(path: Path) -> AgentDefinition:
    return AgentDefinition.model_validate(yaml.safe_load(Path(path).read_text()))


@cache
def library(directory: Path = DEFINITIONS_DIR) -> dict[str, AgentDefinition]:
    defs = [load_definition(p) for p in sorted(Path(directory).glob("*.yaml"))]
    out = {d.id: d for d in defs}
    if len(out) != len(defs):
        raise ValueError("agent ids must be unique")
    return out
