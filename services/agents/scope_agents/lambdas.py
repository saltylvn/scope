"""Lambda entry point for agent runs (build plan 5.3). EventBridge Scheduler invokes it with
`{"agent": "<id>"}` on each scheduled agent's cron.

Environment (set by the CDK stack):
    ORG_ID, DATA_BUCKET, TABLE_NAME    as for the pipeline
    MODEL_PROVIDER                     "none" (default: rules only, no spend) or "bedrock"
    MONTHLY_BUDGET_USD                 the model budget (design 9.5), default 1
    TOPIC_ARN                          where the 80% budget alert goes (optional)
    WORK_DIR                           scratch space, default /tmp/scope

The org's agent switches and setting overrides live in the settings item under `agents`:
`{"<id>": {"enabled": false, "settings": {...}, "minutes_saved": 4}}`. Turning an agent off
stops its next run (build plan 5.9).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path
from typing import Any

import boto3

from scope_common.store import OpsStore
from scope_pipeline.lake import Lake
from scope_pipeline.metrics import load as load_metrics
from scope_pipeline.metrics import marts_connection

from .actions import Approvals
from .budget import Budget, BudgetState
from .definitions import library
from .models import ModelSettings
from .outside_tools import parse_allowlist, toolsets_for
from .runner import run_agent
from .tools import RunContext

log = logging.getLogger("scope.agents")
log.setLevel(logging.INFO)


def agent_switches(stored_settings: dict[str, Any], agent_id: str) -> dict[str, Any]:
    return dict((stored_settings.get("agents") or {}).get(agent_id) or {})


def run(event: dict[str, Any], env: dict[str, str], *, s3=None, dynamodb=None, sns=None):
    agent_id = event.get("agent")
    defs = library()
    if agent_id not in defs:
        raise ValueError(f"unknown agent {agent_id!r}; known: {sorted(defs)}")
    defn = defs[agent_id]
    table = (dynamodb or boto3.resource("dynamodb")).Table(env["TABLE_NAME"])
    store = OpsStore(table, env["ORG_ID"])
    switches = agent_switches(store.settings(), agent_id)
    enabled = bool(switches.get("enabled", defn.enabled_by_default))

    work = Path(env.get("WORK_DIR", "/tmp/scope")) / "agents"  # noqa: S108 (Lambda scratch)
    shutil.rmtree(work, ignore_errors=True)
    con = None
    if enabled:
        Lake(env["DATA_BUCKET"], s3).download("marts/", work / "marts")
        con = marts_connection(work / "marts")
    reviews = store.reviews(limit=1) if enabled else []

    topic = env.get("TOPIC_ARN")

    def alert(state: BudgetState) -> None:
        msg = (
            f"Scope model spend for {state.month} is {state.share:.0%} of the "
            f"${state.limit_usd:.2f} budget. At 100% agents switch to rule-based output."
        )
        log.warning(json.dumps({"event": "budget.alert", "share": round(state.share, 3)}))
        if topic:
            (sns or boto3.client("sns")).publish(
                TopicArn=topic, Subject="Scope model budget at 80%", Message=msg
            )

    ctx = RunContext(
        org_id=env["ORG_ID"],
        agent_id=agent_id,
        run_id="",
        catalogue=load_metrics(),
        con=con,
        approvals=Approvals(store),
        minutes_saved_per_action=float(
            switches.get("minutes_saved", defn.minutes_saved_per_action)
        ),
        review=reviews[0] if reviews else None,
    )
    provider = env.get("MODEL_PROVIDER", "none")
    # Outside MCP servers (5.12): only for a model run, only servers the definition names, and
    # only hosts on this deployment's allowlist (empty unless its config sets one).
    servers = defn.mcp_servers if enabled and provider != "none" else ()
    with toolsets_for(
        servers,
        store.settings().get("mcp_servers"),
        parse_allowlist(env.get("MCP_ALLOWLIST")),
    ) as outside:
        result = run_agent(
            defn,
            ctx,
            models=ModelSettings(provider=provider),  # type: ignore[arg-type]
            budget=Budget(table, float(env.get("MONTHLY_BUDGET_USD", "1")), on_alert=alert),
            store=store,
            enabled=enabled,
            overrides=switches.get("settings"),
            outside=outside,
        )
    if defn.id == "briefing" and result.text and reviews:
        store.put_review({**reviews[0], "narrative": result.text, "narrative_by": result.outcome})
    summary = result.summary()
    summary.pop("tool_calls", None)
    return summary


def handler(event, _context):
    return run(event or {}, dict(os.environ))
