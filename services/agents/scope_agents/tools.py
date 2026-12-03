"""The tool registry (build plan 5.4, design 7.1 plug-in point 2).

Agent definitions name tools; the registry resolves the names into Strands tools bound to one
run's context. A new tool is a new entry here, not a change to the runner.

Rules every tool keeps:

- Read tools read the reviewed metric catalogue and its record queries only. No tool takes SQL.
- The one tool that leads to a change, `propose_action`, only creates a proposal. No tool can
  reach `execute_write`; that is called by the approval path after a person decides.
- Bad input returns how to fix it (the valid choices), never a stack trace, so the model can
  correct itself on the next step.
- Record lists are capped, so a tool result cannot blow the token budget.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import ValidationError
from strands import tool

from .actions import Approvals, Proposal

MAX_RECORDS = 15


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


@dataclass
class RunContext:
    """What one agent run may touch. Built by the runner; tools close over it."""

    org_id: str
    agent_id: str
    run_id: str
    catalogue: Any  # scope_pipeline.metrics.Catalogue
    con: Any  # a DuckDB connection over the org's marts
    approvals: Approvals | None = None
    minutes_saved_per_action: float = 0.0
    auto_approve: bool = False
    allowed_kinds: frozenset[str] = frozenset()
    review: dict[str, Any] | None = None
    proposals: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def note(self, name: str, args: dict[str, Any], ok: bool) -> None:
        self.tool_calls.append({"tool": name, "args": args, "ok": ok})


def _metric_ids(ctx: RunContext, with_records: bool = False) -> list[str]:
    return sorted(m.id for m in ctx.catalogue.metrics.values() if m.records or not with_records)


# ---------------------------------------------------------------- the tools


def get_metric_value(ctx: RunContext, metric_id: str) -> dict[str, Any]:
    if metric_id not in ctx.catalogue.metrics:
        return {"error": f"unknown metric {metric_id!r}", "choose_from": _metric_ids(ctx)}
    m = ctx.catalogue.metrics[metric_id]
    value = ctx.catalogue.value(ctx.con, metric_id)
    return {
        "metric": m.id,
        "label": m.label,
        "value": _plain(value),
        "unit": m.unit,
        "period": m.grain,
        "how": m.description,
    }


def list_metric_records(ctx: RunContext, metric_id: str, limit: int = 10) -> dict[str, Any]:
    if metric_id not in ctx.catalogue.metrics or not ctx.catalogue.metrics[metric_id].records:
        return {
            "error": f"{metric_id!r} has no record list",
            "choose_from": _metric_ids(ctx, with_records=True),
        }
    limit = max(1, min(int(limit), MAX_RECORDS))
    rows = ctx.catalogue.records(ctx.con, metric_id)
    return {"metric": metric_id, "total": len(rows), "records": _plain(rows[:limit])}


def make_proposal(ctx: RunContext, **fields: Any) -> dict[str, Any]:
    if ctx.approvals is None:
        return {"error": "this agent cannot propose actions (its autonomy is 'suggest')"}
    try:
        proposal = Proposal.model_validate(fields)
    except ValidationError as exc:
        problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
        return {"error": "the proposal is not valid", "fix": problems}
    if proposal.kind not in ctx.allowed_kinds:
        return {
            "error": f"this agent may not propose {proposal.kind!r}",
            "choose_from": sorted(ctx.allowed_kinds),
        }
    action = ctx.approvals.propose(
        proposal,
        agent_id=ctx.agent_id,
        run_id=ctx.run_id,
        minutes_saved=ctx.minutes_saved_per_action,
        auto_approve=ctx.auto_approve,
    )
    ctx.proposals.append(action)
    return {"proposed": action["id"], "status": action["status"]}


def weekly_review(ctx: RunContext) -> dict[str, Any]:
    if not ctx.review:
        return {"error": "no weekly review has been computed yet"}
    return ctx.review


# ---------------------------------------------------------------- the registry


@dataclass(frozen=True)
class ToolEntry:
    name: str
    use_when: str
    build: Callable[[RunContext], Any]


def _get_metric(ctx: RunContext) -> Any:
    @tool(name="get_metric", description="Use when you need one number from the catalogue.")
    def get_metric(metric_id: str) -> str:
        """Get a metric's value, unit, period and definition.

        Args:
            metric_id: A metric id from the catalogue, e.g. "pace" or "stale_deals".
        """
        out = get_metric_value(ctx, metric_id)
        ctx.note("get_metric", {"metric_id": metric_id}, "error" not in out)
        return json.dumps(out)

    return get_metric


def _list_records(ctx: RunContext) -> Any:
    @tool(
        name="list_records",
        description="Use when you need the deals, leads or clients behind a metric.",
    )
    def list_records(metric_id: str, limit: int = 10) -> str:
        """List the records behind a metric, at most 15.

        Args:
            metric_id: A metric with a record list, e.g. "stale_deals" or "waiting_leads".
            limit: How many records to return, 1 to 15.
        """
        out = list_metric_records(ctx, metric_id, limit)
        ctx.note("list_records", {"metric_id": metric_id, "limit": limit}, "error" not in out)
        return json.dumps(out)

    return list_records


def _propose_action(ctx: RunContext) -> Any:
    @tool(
        name="propose_action",
        description=(
            "Use when a record needs a follow-up. Creates a proposal a person must approve; "
            "it changes nothing by itself."
        ),
    )
    def propose_action(
        kind: str,
        target_type: str,
        target_id: str,
        target_name: str,
        title: str,
        preview: str,
        reason: str,
    ) -> str:
        """Propose one action for a person to approve.

        Args:
            kind: create_task, draft_email, update_close_date or notify_owner.
            target_type: deal, lead, client or contact.
            target_id: The record's id from list_records.
            target_name: The record's company or client name.
            title: One line saying what will happen.
            preview: The exact task text or email draft a person will see.
            reason: Why, citing the numbers from the record.
        """
        out = make_proposal(
            ctx,
            kind=kind,
            target={"type": target_type, "id": target_id, "name": target_name},
            title=title,
            preview=preview,
            reason=reason,
        )
        ctx.note("propose_action", {"kind": kind, "target_id": target_id}, "error" not in out)
        return json.dumps(out)

    return propose_action


def _get_review(ctx: RunContext) -> Any:
    @tool(name="get_weekly_review", description="Use when writing the weekly business review.")
    def get_weekly_review() -> str:
        """The week's measures compared with last week and the 8-week average."""
        out = weekly_review(ctx)
        ctx.note("get_weekly_review", {}, "error" not in out)
        return json.dumps(_plain(out))

    return get_weekly_review


class ToolRegistry:
    def __init__(self, entries: list[ToolEntry]):
        self.entries = {e.name: e for e in entries}

    def names(self) -> set[str]:
        return set(self.entries)

    def resolve(self, names: list[str], ctx: RunContext) -> list[Any]:
        unknown = [n for n in names if n not in self.entries]
        if unknown:
            raise KeyError(f"unknown tools {unknown}; registered: {sorted(self.entries)}")
        return [self.entries[n].build(ctx) for n in names]


REGISTRY = ToolRegistry(
    [
        ToolEntry("get_metric", "one number from the catalogue", _get_metric),
        ToolEntry("list_records", "the records behind a metric", _list_records),
        ToolEntry("propose_action", "a change for a person to approve", _propose_action),
        ToolEntry("get_weekly_review", "the week's comparisons", _get_review),
    ]
)
