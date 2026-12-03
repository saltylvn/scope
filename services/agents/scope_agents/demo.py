"""Demo agent output (build plan 5.11, design 9.5 layer 4).

    PYTHONPATH=... uv run python -m scope_agents.demo --demo dist/demo

For each demo company, runs every agent once through the real runner, with models off, against
an in-process DynamoDB fake (moto), and writes `<org>/agents.json` for the web app. The demo
therefore costs nothing to build or to serve and makes no model calls. The output is the rule
logic's, and says so; model-written demo output in batch mode waits for the owner's go-ahead
on Bedrock spend.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scope_pipeline.metrics import load, marts_connection

from .actions import Approvals
from .budget import Budget
from .definitions import library
from .hours import hours_saved
from .models import ModelSettings
from .runner import run_agent
from .tools import RunContext

PUBLIC = ("id", "kind", "target", "title", "preview", "reason", "agent_id", "minutes_saved")


def _demo_table(passthrough: tuple[str, ...] = ()):
    for var in ("AWS_PROFILE", "AWS_SESSION_TOKEN"):
        os.environ.pop(var, None)
    # Placeholder values for the in-process fake; moto never sends them anywhere.
    os.environ.update(
        {
            "AWS_ACCESS_KEY_ID": "demo",
            "AWS_SECRET_ACCESS_KEY": "demo",  # noqa: S105 - not a secret
            "AWS_DEFAULT_REGION": "us-east-2",
        }
    )
    import boto3
    from moto import mock_aws

    from scope_common.store import create_table

    # `passthrough` lets the named services reach AWS for real: only the owner-approved smoke test
    # (scope_agents.smoke) passes one; the demo build passes none and stays offline.
    mock = mock_aws(config={"core": {"passthrough": {"services": list(passthrough), "urls": []}}})
    mock.start()
    table = create_table(boto3.resource("dynamodb", region_name="us-east-2"), "scope-demo")
    return mock, table


def company_agents(company: Path, as_of: datetime, table: Any) -> dict[str, Any]:
    from scope_common.store import OpsStore

    org = company.name
    store = OpsStore(table, org)
    reviews = json.loads((company / "reviews.json").read_text())
    catalogue = load()
    con = marts_connection(company / "marts")
    budget = Budget(table, 0.0, clock=lambda: as_of)
    models = ModelSettings(provider="none")
    agents, actions = [], []
    for defn in library().values():
        ctx = RunContext(
            org_id=org,
            agent_id=defn.id,
            run_id=f"demo-{defn.id}",
            catalogue=catalogue,
            con=con,
            approvals=Approvals(store, clock=lambda: as_of),
            minutes_saved_per_action=defn.minutes_saved_per_action,
            review=reviews[0] if reviews else None,
        )
        r = run_agent(defn, ctx, models=models, budget=budget, clock=lambda: as_of)
        for i, p in enumerate(r.proposals, start=1):
            actions.append({**{k: p[k] for k in PUBLIC}, "id": f"{defn.id}-{i}"})
        agents.append(
            {
                "id": defn.id,
                "name": defn.name,
                "persona": defn.persona,
                "purpose": defn.purpose,
                "trigger": defn.trigger.description,
                "mode": defn.mode,
                "autonomy": defn.autonomy,
                "model_tier": defn.model_tier,
                "enabled": defn.enabled_by_default,
                "minutes_saved_per_action": defn.minutes_saved_per_action,
                "latest_run": {
                    "outcome": r.outcome,
                    "text": r.text,
                    "reason": r.reason,
                    "proposals": len(r.proposals),
                    "cost_usd": r.cost_usd,
                },
            }
        )
    con.close()
    waiting = hours_saved([{**a, "status": "approved"} for a in actions])
    return {
        "as_of": as_of.date().isoformat(),
        "models": "off",
        "note": "Demo output from each agent's rules; no model calls. Approving here is "
        "kept in this browser only and changes nothing.",
        "agents": agents,
        "pending": actions,
        "if_all_approved": waiting,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path, default=Path("dist/demo"))
    args = parser.parse_args()
    mock, table = _demo_table()
    try:
        for entry in json.loads((args.demo / "companies.json").read_text()):
            company = args.demo / entry["org_id"]
            snapshot = json.loads((company / "snapshot.json").read_text())
            as_of = datetime.fromisoformat(snapshot["as_of"]).replace(tzinfo=UTC)
            out = company_agents(company, as_of, table)
            (company / "agents.json").write_text(json.dumps(out, indent=2, default=str) + "\n")
            print(f"{entry['org_id']}: {len(out['pending'])} proposals")
    finally:
        mock.stop()


if __name__ == "__main__":
    main()
