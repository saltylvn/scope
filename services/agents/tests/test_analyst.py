"""The Analyst (build plan 6.3): rules first, the model on top, every model answer checked.
Model turns are recorded replies; nothing here calls Bedrock."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from scope_agents.analyst import ask
from scope_agents.budget import Budget
from scope_agents.models import ModelSettings
from scope_pipeline.ask import AskDatabase

ORG = "cedar-pine-home"
NOW = lambda: datetime(2026, 12, 3, 12, tzinfo=UTC)  # noqa: E731
RECORDED = ModelSettings(provider="recorded")
OFF = ModelSettings(provider="none")
ODD = "Which salesperson has the most open deals in Proposal?"
GOOD_SQL = (
    "SELECT owner_name, count(*) AS deals FROM ask_deals WHERE status = 'open' "
    "GROUP BY owner_name ORDER BY deals DESC, owner_name LIMIT 1"
)


@pytest.fixture(scope="module")
def db(demo_root):
    database = AskDatabase(demo_root / ORG / "marts")
    yield database
    database.close()


def _ask(db, table, question, replies=None, models=RECORDED, limit=1.0):
    return ask(
        question,
        db,
        org_id=ORG,
        models=models,
        budget=Budget(table, limit, clock=NOW),
        replies=replies,
    )


def _top(db) -> int:
    return db.run(GOOD_SQL).rows[0][1]


def test_a_reviewed_question_never_reaches_the_model(db, table):
    out = _ask(db, table, "What is our win rate?", replies=[{"text": "never sent"}])
    assert out["answered"] and out["source"] == "rules" and out["rule"] == "win_rate"
    assert out["sql"] and out["period"]


def test_models_off_and_no_rule_says_so(db, table):
    out = _ask(db, table, ODD, models=OFF)
    assert not out["answered"] and "examples" in out["text"]


def test_a_checked_model_answer_shows_figure_period_and_query(db, table):
    top = _top(db)
    reply = {"figure": top, "label": "Open deals", "period": "open deals today", "sql": GOOD_SQL}
    out = _ask(
        db,
        table,
        ODD,
        replies=[{"tool": "run_query", "input": {"sql": GOOD_SQL}}, {"text": json.dumps(reply)}],
    )
    assert out["answered"] and out["source"] == "model"
    assert out["figure"] == top and out["period"] and out["sql"].startswith("SELECT owner_name")


def test_a_refused_query_is_fixed_on_the_next_step(db, table):
    top = _top(db)
    reply = {"figure": top, "label": "Open deals", "period": "today", "sql": GOOD_SQL}
    out = _ask(
        db,
        table,
        ODD,
        replies=[
            {"tool": "run_query", "input": {"sql": "SELECT * FROM deals"}},
            {"tool": "run_query", "input": {"sql": GOOD_SQL}},
            {"text": json.dumps(reply)},
        ],
    )
    assert out["answered"] and out["figure"] == top


def test_an_invented_figure_is_not_shown(db, table):
    reply = {"figure": 987654, "label": "Open deals", "period": "today", "sql": GOOD_SQL}
    out = _ask(
        db,
        table,
        ODD,
        replies=[{"tool": "run_query", "input": {"sql": GOOD_SQL}}, {"text": json.dumps(reply)}],
    )
    assert not out["answered"] and "could not answer" in out["text"]
    assert out["note"] == "figure not in result"


def test_an_answer_from_sql_that_never_ran_is_not_shown(db, table):
    reply = {"figure": 3, "label": "x", "period": "today", "sql": "SELECT 3 AS v FROM ask_deals"}
    out = _ask(db, table, ODD, replies=[{"text": json.dumps(reply)}])
    assert not out["answered"] and out["note"] == "sql did not run"


def test_hostile_sql_from_the_model_never_runs(db, table):
    reply = {"figure": 1, "label": "x", "period": "today", "sql": "DROP TABLE ask_deals"}
    out = _ask(
        db,
        table,
        ODD,
        replies=[
            {"tool": "run_query", "input": {"sql": "DROP TABLE ask_deals"}},
            {"text": json.dumps(reply)},
        ],
    )
    assert not out["answered"]
    assert db.run("SELECT count(*) FROM ask_deals").rows[0][0] > 0


def test_braces_in_a_question_do_not_break_the_prompt(db, table):
    out = _ask(db, table, "what about {schema} and {0}?", replies=[{"text": "{}"}])
    assert not out["answered"]


def test_used_up_budget_means_no_model_call(db, table):
    out = _ask(db, table, ODD, replies=[{"text": "never sent"}], limit=0.0)
    assert not out["answered"] and out["outcome"] == "fallback"


# ---------------------------------------------------------------- 6.4 the daily cap

from scope_agents.ask_cap import AskCap  # noqa: E402


def test_the_daily_cap_is_enforced(table):
    cap = AskCap(table, 3, clock=NOW)
    assert [cap.take() for _ in range(5)] == [True, True, True, False, False]
    assert cap.used_today() == 3
    tomorrow = AskCap(table, 3, clock=lambda: datetime(2026, 12, 4, 0, 1, tzinfo=UTC))
    assert tomorrow.take() and tomorrow.used_today() == 1


def test_a_zero_cap_never_calls_the_model(table):
    assert not AskCap(table, 0, clock=NOW).take()


def test_capped_questions_get_worked_examples_not_the_model(db, table):
    cap = AskCap(table, 1, clock=NOW)
    first = ask(
        ODD,
        db,
        org_id=ORG,
        models=RECORDED,
        budget=Budget(table, 1.0, clock=NOW),
        replies=[{"text": "{}"}],
        cap=cap,
    )
    second = ask(
        ODD,
        db,
        org_id=ORG,
        models=RECORDED,
        budget=Budget(table, 1.0, clock=NOW),
        replies=[{"text": "never sent"}],
        cap=cap,
    )
    assert first["source"] != "capped"
    assert second["source"] == "capped" and "examples" in second["text"]


def test_reviewed_questions_do_not_use_the_cap(db, table):
    cap = AskCap(table, 1, clock=NOW)
    for _ in range(3):
        out = ask(
            "What is our win rate?",
            db,
            org_id=ORG,
            models=RECORDED,
            budget=Budget(table, 1.0, clock=NOW),
            cap=cap,
        )
        assert out["source"] == "rules"
    assert cap.used_today() == 0
