"""The shared runner, the tool registry and the version 1 agents (build plan 5.3, 5.4, 5.6-5.8).
Every model turn is a recorded reply; nothing here calls Bedrock."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from scope_agents.budget import Budget
from scope_agents.definitions import AgentDefinition, library, load_definition
from scope_agents.library import allowed_numbers, unsupported_numbers
from scope_agents.models import ModelSettings
from scope_agents.runner import run_agent, visible_text
from scope_agents.tools import REGISTRY

NOW = lambda: datetime(2026, 12, 3, 12, tzinfo=UTC)  # noqa: E731
MODELS = ModelSettings(provider="recorded")


def budget(table, limit=1.0):
    return Budget(table, limit, clock=NOW)


def test_library_loads_and_every_tool_is_registered():
    lib = library()
    assert set(lib) == {
        "pipeline_hygiene",
        "briefing",
        "lead_watch",
        "client_watch",
        "analyst",
        "chime_in",
    }
    for d in lib.values():
        assert set(d.tools) <= REGISTRY.names(), d.id


def test_a_definition_file_alone_adds_an_agent(tmp_path, ctx, store, table, demo_root):
    (tmp_path / "pace_check.yaml").write_text(
        "id: pace_check\nname: Pace check\npersona: Scope Analyst\n"
        "purpose: Says the quarter's pace.\n"
        "trigger: {kind: mention, description: When asked}\n"
        "tools: [get_metric]\nautonomy: suggest\nminutes_saved_per_action: 1\n"
        "instructions: Answer from get_metric only.\ntask: What is our pace?\n"
    )
    defn = load_definition(tmp_path / "pace_check.yaml")
    replies = [{"tool": "get_metric", "input": {"metric_id": "pace"}}, {"text": "Pace is shown."}]
    r = run_agent(
        defn, ctx, models=MODELS, budget=budget(table), store=store, replies=replies, clock=NOW
    )
    assert r.outcome == "model" and r.text == "Pace is shown."
    assert r.tool_calls == [{"tool": "get_metric", "args": {"metric_id": "pace"}, "ok": True}]
    (run,) = store.runs("2026-12")
    assert run["component"] == "agent:pace_check" and run["detail"]["model_turns"] == 2


def test_definitions_reject_unsafe_combinations():
    base = dict(
        id="x",
        name="X",
        persona="P",
        purpose="p",
        trigger={"kind": "mention", "description": "d"},
        minutes_saved_per_action=1,
        mode="rules",
    )
    with pytest.raises(ValueError):
        AgentDefinition(**base, autonomy="suggest", tools=("propose_action",))
    with pytest.raises(ValueError):
        AgentDefinition(**base, autonomy="act_automatically", action_kinds=("draft_email",))
    with pytest.raises(ValueError):
        AgentDefinition(**{**base, "mode": "agent"})


def test_tools_return_how_to_fix_bad_input(ctx):
    from scope_agents.tools import get_metric_value, list_metric_records, make_proposal

    assert "choose_from" in get_metric_value(ctx, "nope")
    assert "choose_from" in list_metric_records(ctx, "pace")
    ctx.allowed_kinds = frozenset({"create_task"})
    bad = make_proposal(
        ctx,
        kind="create_task",
        target={"type": "deal", "id": "x"},
        title="",
        preview="p",
        reason="why not",
    )
    assert bad["error"] == "the proposal is not valid" and bad["fix"]
    wrong = make_proposal(
        ctx,
        kind="draft_email",
        target={"type": "deal", "id": "x"},
        title="Write",
        preview="p",
        reason="because",
    )
    assert wrong["choose_from"] == ["create_task"]


def test_record_lists_are_capped(ctx):
    from scope_agents.tools import list_metric_records

    assert len(list_metric_records(ctx, "stale_deals", limit=500)["records"]) <= 15


# ---------------------------------------------------------------- pipeline hygiene (5.6)


def test_hygiene_rules_propose_a_follow_up_for_every_planted_deal(ctx, store, table, planted):
    defn = library()["pipeline_hygiene"].model_copy(update={"mode": "rules"})
    r = run_agent(defn, ctx, models=MODELS, budget=budget(table), store=store, clock=NOW)
    tasks = {p["target"]["id"] for p in r.proposals if p["kind"] == "create_task"}
    dates = {p["target"]["id"] for p in r.proposals if p["kind"] == "update_close_date"}
    assert tasks == set(planted["stale_deals"])
    assert dates <= set(planted["past_due_deals"]) and dates
    assert all(p["status"] == "pending" for p in r.proposals)
    assert r.cost_usd == 0 and r.model_turns == 0


def test_hygiene_model_run_is_checked_and_gaps_filled(ctx, store, table, planted):
    first = sorted(planted["stale_deals"])[0]
    replies = [
        {"tool": "list_records", "input": {"metric_id": "stale_deals"}},
        {
            "tool": "propose_action",
            "input": {
                "kind": "create_task",
                "target_type": "deal",
                "target_id": first,
                "target_name": "A client",
                "title": "Follow up this week",
                "preview": "Call them and agree a next step.",
                "reason": "Quiet for over 30 days.",
            },
        },
        {"text": "I proposed 1 follow-up."},
    ]
    r = run_agent(
        library()["pipeline_hygiene"],
        ctx,
        models=MODELS,
        budget=budget(table),
        store=store,
        replies=replies,
        clock=NOW,
    )
    assert r.outcome == "model" and r.model_turns == 3 and r.cost_usd > 0
    tasks = {p["target"]["id"] for p in r.proposals if p["kind"] == "create_task"}
    assert tasks == set(planted["stale_deals"]), "the check filled what the model missed"
    assert "rules added" in r.note
    n = len(r.proposals)
    assert r.text.startswith("I proposed 1 follow-up. ")
    assert r.text.endswith(
        f"added from the rules, so {n} follow-ups proposed for stale or past-due deals."
    )


def test_budget_used_up_falls_back_to_rules_with_no_model_call(ctx, store, table, planted):
    b = budget(table, limit=1.0)
    b.reserve(1.0)
    r = run_agent(
        library()["pipeline_hygiene"],
        ctx,
        models=MODELS,
        budget=b,
        store=store,
        replies=[{"text": "never sent"}],
        clock=NOW,
    )
    assert r.outcome == "fallback" and "used up" in r.reason
    assert r.model_turns == 0
    assert {p["target"]["id"] for p in r.proposals if p["kind"] == "create_task"} == set(
        planted["stale_deals"]
    )


def test_switched_off_agent_does_nothing(ctx, store, table):
    r = run_agent(
        library()["pipeline_hygiene"],
        ctx,
        models=MODELS,
        budget=budget(table),
        store=store,
        enabled=False,
        clock=NOW,
    )
    assert r.outcome == "off" and r.proposals == []


# ---------------------------------------------------------------- briefing (5.7)


def test_every_number_in_an_accepted_narrative_is_in_the_review(ctx, store, table):
    review = ctx.review
    top = review["top"][0]["headline"]  # e.g. "Revenue won: $27,100, up 200% ..."
    good = f"A strong week. {top}. Keep the reply times down."
    r = run_agent(
        library()["briefing"],
        ctx,
        models=MODELS,
        budget=budget(table),
        store=store,
        replies=[{"tool": "get_weekly_review", "input": {}}, {"text": good}],
        clock=NOW,
    )
    assert r.outcome == "model" and r.text == good
    assert unsupported_numbers(r.text, review) == []


def test_a_narrative_with_an_invented_number_is_replaced(ctx, store, table):
    bad = "Revenue won jumped to $99,999, a 412% rise. Great work."
    r = run_agent(
        library()["briefing"],
        ctx,
        models=MODELS,
        budget=budget(table),
        store=store,
        replies=[{"tool": "get_weekly_review", "input": {}}, {"text": bad}],
        clock=NOW,
    )
    assert "$99,999" not in r.text and "unsupported numbers" in r.note
    assert unsupported_numbers(r.text, ctx.review) == []


def test_briefing_proposes_nothing(ctx, store, table):
    r = run_agent(
        library()["briefing"].model_copy(update={"mode": "rules"}),
        ctx,
        models=MODELS,
        budget=budget(table),
        store=store,
        clock=NOW,
    )
    assert r.proposals == [] and r.text.startswith("Week of")
    assert allowed_numbers(ctx.review)


# ---------------------------------------------------------------- watches (5.8)


def test_lead_watch_flags_planted_waiting_leads(ctx, store, table, planted):
    r = run_agent(
        library()["lead_watch"], ctx, models=MODELS, budget=budget(table), store=store, clock=NOW
    )
    flagged = {p["target"]["id"] for p in r.proposals}
    assert flagged and flagged <= set(planted["waiting_leads"])
    assert all(p["kind"] == "notify_owner" for p in r.proposals)
    again = run_agent(
        library()["lead_watch"], ctx, models=MODELS, budget=budget(table), store=store, clock=NOW
    )
    assert {p["id"] for p in again.proposals} <= {p["id"] for p in r.proposals}


def test_client_watch_flags_planted_clients(ctx, store, table, planted):
    r = run_agent(
        library()["client_watch"], ctx, models=MODELS, budget=budget(table), store=store, clock=NOW
    )
    flagged = {p["target"]["id"] for p in r.proposals}
    expected = {planted["quiet_client"], *planted["drifting_clients"]}
    assert expected & flagged, (expected, flagged)
    assert json.dumps(r.summary())  # run history is serialisable


def test_demo_output_needs_no_model_and_lists_every_agent(demo_root, table):
    from scope_agents.demo import company_agents

    as_of = datetime(2026, 12, 3, tzinfo=UTC)
    out = company_agents(demo_root / "cedar-pine-home", as_of, table)
    assert {a["id"] for a in out["agents"]} == set(library())
    assert all(a["latest_run"]["cost_usd"] == 0 for a in out["agents"])
    assert all(a["latest_run"]["outcome"] == "rules" for a in out["agents"])
    assert out["pending"] and len({a["id"] for a in out["pending"]}) == len(out["pending"])
    assert out["if_all_approved"]["total_minutes"] == sum(
        a["minutes_saved"] for a in out["pending"]
    )


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("<thinking>I have the data.</thinking>\n\nA strong week.", "A strong week."),
        ("A strong week.<THINKING>note</THINKING> Keep going.", "A strong week. Keep going."),
        ("A strong week.\n<thinking>unfinished", "A strong week."),
        ("No tags here.", "No tags here."),
    ],
)
def test_the_models_thinking_is_never_shown(raw, shown):
    """Nova Lite and Micro wrote <thinking> blocks in the 5.1 smoke test (2026-12-03)."""
    assert visible_text(raw) == shown


def test_a_briefing_with_thinking_tags_shows_only_the_answer(ctx, store, table):
    top = ctx.review["top"][0]["headline"]
    raw = f"<thinking>I will write the review.</thinking>\n\nA strong week. {top}."
    r = run_agent(
        library()["briefing"],
        ctx,
        models=MODELS,
        budget=budget(table),
        store=store,
        replies=[{"tool": "get_weekly_review", "input": {}}, {"text": raw}],
        clock=NOW,
    )
    assert r.outcome == "model" and r.text == f"A strong week. {top}."
