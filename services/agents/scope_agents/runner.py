"""The shared runner (build plan 5.3, design 4.3 and 9.1).

One function runs any definition:

1. Off, or `rules` mode: the rule logic only. No model, no spend.
2. `agent` mode: a Strands agent with the definition's instructions, its resolved tools, and the
   tier's model wrapped in `GuardedModel` (budget and step limit). The check then verifies the
   model's output in code.
3. Budget used up, step limit hit, or any model error: the rule logic instead (design 9.5), and
   the run says why.

Every run is written to run history (`agent:<id>` in the month's RUNS partition) with its
outcome, proposals, model turns, tokens, cost, and each tool call, so wasted turns show.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from strands import Agent

from .budget import Budget
from .definitions import AgentDefinition
from .guard import GuardedModel, root_cause, stopped_by_guard
from .library import LOGIC, Outcome
from .models import ModelSettings, approved, build_model
from .tools import REGISTRY, RunContext

log = logging.getLogger(__name__)
RunOutcome = Literal["model", "rules", "fallback", "off"]


@dataclass
class RunResult:
    agent_id: str
    run_id: str
    outcome: RunOutcome
    text: str
    proposals: list[dict[str, Any]]
    reason: str = ""
    note: str = ""
    model_turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        out = asdict(self)
        out["proposals"] = [p["id"] for p in self.proposals]
        return out


def _settings(defn: AgentDefinition, overrides: dict | None) -> dict[str, Any]:
    return {k: defn.setting(k, overrides) for k in defn.settings}


def run_agent(
    defn: AgentDefinition,
    ctx: RunContext,
    *,
    models: ModelSettings,
    budget: Budget,
    store: Any = None,
    enabled: bool = True,
    overrides: dict | None = None,
    replies: list[dict] | None = None,
    outside: dict[str, Any] | None = None,
    clock=lambda: datetime.now(UTC),
) -> RunResult:
    """Run one agent once. `replies` feeds the recorded model in tests and the demo."""
    started_at = clock()
    t0 = time.monotonic()
    ctx.agent_id = defn.id
    ctx.run_id = ctx.run_id or uuid.uuid4().hex
    ctx.allowed_kinds = frozenset(defn.action_kinds)
    ctx.auto_approve = defn.autonomy == "act_automatically"
    if defn.autonomy == "suggest":
        ctx.approvals = None
    settings = _settings(defn, overrides)
    logic = LOGIC.get(defn.id)

    result = RunResult(defn.id, ctx.run_id, "off", "", [])
    if not enabled:
        result.text = "Switched off."
    elif defn.mode == "rules" or models.provider == "none":
        if logic is None:
            raise KeyError(f"{defn.id} is a rules agent with no rule logic in library.py")
        out = logic.rules(ctx, settings)
        result.outcome, result.text = "rules", out.text
        if defn.mode == "agent":
            result.reason = "models are off for this deployment"
    else:
        result = _run_model(defn, ctx, settings, models, budget, replies, logic, outside)

    result.proposals = list(ctx.proposals)
    result.tool_calls = list(ctx.tool_calls)
    result.seconds = round(time.monotonic() - t0, 3)
    if store is not None:
        status = "failed" if result.outcome == "fallback" and not result.text else "succeeded"
        store.record_run(f"agent:{defn.id}", status, started_at, clock(), result.summary())
    log.info("agent.run %s", {k: v for k, v in result.summary().items() if k != "text"})
    return result


THINKING = re.compile(r"<thinking>.*?(?:</thinking>|$)", re.DOTALL | re.IGNORECASE)


def visible_text(text: str) -> str:
    """The reply a person reads: Nova writes its reasoning in <thinking> tags before tool calls
    and sometimes before the answer (seen in the 5.1 smoke test); that part is never shown."""
    return re.sub(r"\n{3,}", "\n\n", THINKING.sub("", text)).strip()


def _run_model(
    defn: AgentDefinition,
    ctx: RunContext,
    settings: dict[str, Any],
    models: ModelSettings,
    budget: Budget,
    replies: list[dict] | None,
    logic: Any,
    outside: dict[str, Any] | None = None,
) -> RunResult:
    model_id, max_tokens = models.resolve(defn.model_tier)
    guarded = GuardedModel(
        build_model(models, defn.model_tier, replies or []),
        budget=budget,
        price=approved().price(model_id),
        max_tokens=max_tokens,
        max_steps=defn.max_steps,
    )
    tools = REGISTRY.resolve(list(defn.tools), ctx)
    # Outside MCP tools (5.12): only from servers this definition names and the run was given,
    # each already checked against the deployment's allowlist by `outside_tools.Toolset`.
    for name in defn.mcp_servers:
        if outside and name in outside:
            tools += outside[name].tools(ctx)
    agent = Agent(
        model=guarded,
        tools=tools,
        system_prompt=defn.instructions.format(**settings),
        callback_handler=None,
        name=defn.persona,
    )
    result = RunResult(defn.id, ctx.run_id, "model", "", [])
    try:
        text = visible_text(str(agent(defn.task.format(**settings))))
        out = logic.check(ctx, settings, text) if logic and logic.check else Outcome(text, True)
        result.text, result.note = out.text, out.note
    except Exception as exc:
        stop = stopped_by_guard(exc)
        root = root_cause(exc)
        result.reason = str(stop) if stop else f"model error: {type(root).__name__}"
        # The provider's message names the problem (bad request, throttling); it holds no secrets.
        log.warning("agent.fallback %s %s: %.300s", defn.id, result.reason, root)
        if logic is None:
            result.outcome = "fallback"
        else:
            out = logic.rules(ctx, settings)
            result.outcome, result.text = "fallback", out.text
    u = guarded.usage
    result.model_turns, result.input_tokens, result.output_tokens = (
        u.calls,
        u.input_tokens,
        u.output_tokens,
    )
    result.cost_usd = round(u.cost_usd, 6)
    return result
