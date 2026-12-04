"""Ask-your-data, end to end (build plan 6.3, design 9.4): rules first, the Analyst model on top.

1. A reviewed question (`data/ask/questions.yaml`) is answered by its SQL. No model, no cost.
2. Otherwise, when the deployment has models on, the Analyst agent writes SQL, runs it through
   the guard (`scope_pipeline.ask`), and replies with JSON that `library.analyst_check` accepts
   only if the figure came from a query that ran in this run.
3. Otherwise the person gets a plain "I could not answer" and example questions.

Every answer carries the figure, the period and the query, so a person can see how it was
worked out. The demo cap (6.4) is applied by the caller before step 2.
"""

from __future__ import annotations

import json
from typing import Any

from scope_pipeline import ask_rules
from scope_pipeline.ask import AskDatabase, schema_text

from .ask_cap import AskCap
from .budget import Budget
from .definitions import library
from .models import ModelSettings
from .runner import RunResult, run_agent
from .tools import RunContext

MAX_QUESTION_CHARS = 300


def _escape(text: str) -> str:
    """Text placed into a definition is formatted with str.format by the runner."""
    return text.replace("{", "{{").replace("}", "}}")


def ask(
    question: str,
    db: AskDatabase,
    *,
    org_id: str,
    models: ModelSettings,
    budget: Budget,
    store: Any = None,
    replies: list[dict] | None = None,
    cap: AskCap | None = None,
) -> dict[str, Any]:
    question = " ".join(str(question).split())[:MAX_QUESTION_CHARS]
    if not question:
        return {"answered": False, "source": "none", "text": "Ask a question first."}

    rule_answer = ask_rules.answer(db, question)
    if rule_answer is not None:
        return {"answered": True, **rule_answer}

    if models.provider == "none":
        return {
            "answered": False,
            "source": "none",
            "question": question,
            "text": "That question is not one of the reviewed questions, and the AI Analyst is "
            "off for this deployment. Try one of the examples.",
        }

    if cap is not None and not cap.take():
        return {
            "answered": False,
            "source": "capped",
            "question": question,
            "text": "Today's AI questions are used up. Reviewed questions still answer, and the "
            "worked examples show what the Analyst does.",
        }

    base = library()["analyst"]
    defn = base.model_copy(
        update={
            "instructions": base.instructions.replace(
                "<<schema>>", _escape(schema_text(db.catalogue))
            ),
            "task": _escape(question),
        }
    )
    ctx = RunContext(
        org_id=org_id, agent_id="analyst", run_id="", catalogue=db.catalogue, con=None, ask_db=db
    )
    result: RunResult = run_agent(
        defn, ctx, models=models, budget=budget, store=store, replies=replies
    )
    try:
        out = json.loads(result.text)
    except json.JSONDecodeError:
        out = {"answered": False, "text": result.text}
    out.update(
        {
            "question": question,
            "source": "model" if out.get("answered") else "none",
            "outcome": result.outcome,
            "note": result.note or result.reason,
            "cost_usd": result.cost_usd,
        }
    )
    if out.get("answered"):
        out.setdefault("unit", "")
    return out
