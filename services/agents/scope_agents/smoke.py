"""Live model smoke test (build plan 5.1). Spends real Bedrock credits, so it runs only by hand.

    AWS_BEARER_TOKEN_BEDROCK=... make model-smoke

Runs each model-using agent once (the `small` tier through pipeline hygiene, the `main` tier
through the weekly briefing) against one demo company, with the real runner, guard and budget.
The budget table is an in-process fake; only `bedrock-runtime` reaches AWS. A hard cap in code
(`--cap-usd`, default $0.25) stops the run before any call that could pass it.

Never run in CI or tests: the owner approves each run (design 9.5 layer 6).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from scope_pipeline.metrics import load, marts_connection

from .actions import Approvals
from .budget import Budget
from .definitions import library
from .demo import _demo_table
from .models import ModelSettings, approved
from .runner import run_agent
from .tools import RunContext

MODEL_AGENTS = ("pipeline_hygiene", "briefing")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--i-approve-spend", action="store_true", help="required: the owner approved this run"
    )
    parser.add_argument("--demo", type=Path, default=Path("dist/demo"))
    parser.add_argument("--company", default="cedar-pine-home")
    parser.add_argument("--cap-usd", type=float, default=0.25)
    args = parser.parse_args()
    if not args.i_approve_spend:
        print(
            "Refusing: this calls Bedrock and spends credits. "
            "Pass --i-approve-spend once the owner approves."
        )
        return 2
    if not os.environ.get("AWS_BEARER_TOKEN_BEDROCK") and not os.environ.get("AWS_PROFILE"):
        print(
            "No Bedrock credentials: set AWS_BEARER_TOKEN_BEDROCK "
            "(a short-term Bedrock API key) or AWS_PROFILE."
        )
        return 2
    if args.cap_usd > 1:
        print("Refusing: --cap-usd above $1 needs a change to this script, reviewed by the owner.")
        return 2

    region = approved().region
    company = args.demo / args.company
    snapshot = json.loads((company / "snapshot.json").read_text())
    as_of = datetime.fromisoformat(snapshot["as_of"]).replace(tzinfo=UTC)
    reviews = json.loads((company / "reviews.json").read_text())

    profile = os.environ.pop("AWS_PROFILE", None)
    mock, table = _demo_table(passthrough=("bedrockruntime",))
    if profile:
        os.environ["AWS_PROFILE"] = profile
    try:
        from scope_common.store import OpsStore

        store = OpsStore(table, args.company)
        budget = Budget(table, args.cap_usd)
        models = ModelSettings(provider="bedrock")
        con = marts_connection(company / "marts")
        catalogue = load()
        total = 0.0
        ok = True
        for agent_id in MODEL_AGENTS:
            defn = library()[agent_id]
            ctx = RunContext(
                org_id=args.company,
                agent_id=agent_id,
                run_id=f"smoke-{agent_id}",
                catalogue=catalogue,
                con=con,
                approvals=Approvals(store, clock=lambda: as_of),
                minutes_saved_per_action=defn.minutes_saved_per_action,
                review=reviews[0] if reviews else None,
            )
            r = run_agent(defn, ctx, models=models, budget=budget)
            model_id, _ = models.resolve(defn.model_tier)
            total += r.cost_usd
            ok = ok and r.outcome == "model"
            print(f"\n== {defn.name} ({defn.model_tier} tier: {model_id}, {region})")
            why = f" ({r.reason})" if r.reason else ""
            note = f"; {r.note}" if r.note else ""
            print(f"outcome: {r.outcome}{why}{note}")
            print(
                f"model turns: {r.model_turns}, tokens in/out: {r.input_tokens}/{r.output_tokens}, "
                f"cost: ${r.cost_usd:.6f}, {r.seconds}s"
            )
            print(f"tools called: {[c['tool'] for c in r.tool_calls]}")
            print(f"proposals: {len(r.proposals)}")
            print(f"text: {r.text}")
        con.close()
        state = budget.state()
        print(f"\nTotal: ${total:.6f} (budget ledger: {state}). Cap: ${args.cap_usd:.2f}.")
        print(
            "PASS: both tiers answered through the model."
            if ok
            else "CHECK: a run fell back to rules; see above."
        )
        return 0 if ok else 1
    finally:
        mock.stop()


if __name__ == "__main__":
    sys.exit(main())
