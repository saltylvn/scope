"""Stage 2 of Slack chime-in (build plan 7.7, design §10): the small model judges whether a
reply would help. Called only after stage 1 (rules, no cost) has passed. With models off there
is no stage 2 and Scope stays quiet."""

from __future__ import annotations

import json
from typing import Any

from .analyst import _escape
from .budget import Budget
from .definitions import library
from .models import ModelSettings
from .runner import run_agent
from .tools import RunContext

MAX_MESSAGE_CHARS = 1000


def judge(
    message: str,
    topic: str,
    insight: str,
    *,
    org_id: str,
    models: ModelSettings,
    budget: Budget,
    store: Any = None,
    replies: list[dict] | None = None,
) -> dict[str, Any]:
    """`{"helpful": bool, "confidence": float, "reply": str, "cost_usd": float}`."""
    if models.provider == "none":
        return {"helpful": False, "confidence": 0.0, "reply": "", "cost_usd": 0.0}
    base = library()["chime_in"]
    defn = base.model_copy(
        update={
            "instructions": base.instructions.replace("<<topic>>", _escape(topic)).replace(
                "<<insight>>", _escape(insight)
            ),
            "task": _escape(message[:MAX_MESSAGE_CHARS]),
        }
    )
    ctx = RunContext(
        org_id=org_id,
        agent_id="chime_in",
        run_id="",
        catalogue=None,
        con=None,
        chime={"topic": topic, "insight": insight},
    )
    result = run_agent(defn, ctx, models=models, budget=budget, store=store, replies=replies)
    try:
        out = json.loads(result.text)
    except json.JSONDecodeError:
        out = {"helpful": False, "confidence": 0.0, "reply": ""}
    out["cost_usd"] = result.cost_usd
    return out
