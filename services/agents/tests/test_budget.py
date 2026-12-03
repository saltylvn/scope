"""The monthly budget and the guarded model (build plan 5.2, design 9.5 layers 2 and 3)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime

import pytest
from strands import Agent

from scope_agents.budget import Budget, BudgetExhausted
from scope_agents.guard import GuardedModel, StepLimitReached, stopped_by_guard
from scope_agents.models import Price, RecordedModel

DEC = lambda: datetime(2026, 12, 3, tzinfo=UTC)  # noqa: E731
JAN = lambda: datetime(2027, 1, 2, tzinfo=UTC)  # noqa: E731


def test_under_budget_reserves_and_settles(table):
    b = Budget(table, 1.0, clock=DEC)
    r = b.reserve(0.10)
    assert b.state().committed_usd == pytest.approx(0.10)
    b.settle(r, 0.02)
    s = b.state()
    assert s.committed_usd == pytest.approx(0.02) and s.spent_usd == pytest.approx(0.02)
    assert s.calls == 1 and not s.alerted


def test_a_call_that_would_cross_the_budget_is_refused(table):
    b = Budget(table, 1.0, clock=DEC)
    b.reserve(0.95)
    with pytest.raises(BudgetExhausted):
        b.reserve(0.06)
    assert b.state().committed_usd == pytest.approx(0.95), "a refused call holds nothing"
    b.reserve(0.05)  # exactly to the limit is allowed
    with pytest.raises(BudgetExhausted):
        b.reserve(0.000001)


def test_alert_fires_once_at_80_percent(table):
    seen = []
    b = Budget(table, 1.0, on_alert=seen.append, clock=DEC)
    b.reserve(0.5)
    assert seen == []
    b.reserve(0.3)
    b.reserve(0.1)
    assert len(seen) == 1 and seen[0].share >= 0.8


def test_the_month_resets_the_counter(table):
    Budget(table, 1.0, clock=DEC).reserve(1.0)
    with pytest.raises(BudgetExhausted):
        Budget(table, 1.0, clock=DEC).reserve(0.01)
    Budget(table, 1.0, clock=JAN).reserve(0.01)


def test_raising_the_budget_lets_calls_through(table):
    Budget(table, 1.0, clock=DEC).reserve(1.0)
    Budget(table, 2.0, clock=DEC).reserve(0.5)


def test_concurrent_reservations_never_overspend(table):
    b = Budget(table, 1.0, clock=DEC)
    wins, losses = [], []

    def go():
        try:
            b.reserve(0.3)
            wins.append(1)
        except BudgetExhausted:
            losses.append(1)

    threads = [threading.Thread(target=go) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(wins) == 3 and len(losses) == 3
    assert b.state().committed_usd <= 1.0


PRICE = Price(0.06, 0.24)


def guarded(table, replies, limit=1.0, steps=5, max_tokens=900):
    inner = RecordedModel(replies)
    return inner, GuardedModel(
        inner,
        budget=Budget(table, limit, clock=DEC),
        price=PRICE,
        max_tokens=max_tokens,
        max_steps=steps,
    )


def test_guarded_model_settles_to_reported_usage(table):
    usage = {"inputTokens": 1000, "outputTokens": 100}
    inner, g = guarded(table, [{"text": "hi", "usage": usage}])
    Agent(model=g, callback_handler=None)("hello")
    assert g.usage.calls == 1
    assert g.usage.cost_usd == pytest.approx(PRICE.cost(1000, 100))
    assert g.budget.state().committed_usd == pytest.approx(PRICE.cost(1000, 100), abs=1e-6)


def test_over_budget_call_is_never_made(table):
    inner, g = guarded(table, [{"text": "hi"}], limit=0.0001, max_tokens=900)
    with pytest.raises(BudgetExhausted):
        Agent(model=g, callback_handler=None)("hello")
    assert inner.calls == [], "the model was never asked"


def test_step_limit_stops_a_looping_agent(table):
    from strands import tool

    @tool
    def ping() -> str:
        """Use when asked to ping."""
        return "pong"

    loop = [{"tool": "ping", "input": {}}] * 10
    inner, g = guarded(table, loop, steps=3)
    with pytest.raises(Exception) as info:
        Agent(model=g, tools=[ping], callback_handler=None)("ping forever")
    assert isinstance(stopped_by_guard(info.value), StepLimitReached)
    assert len(inner.calls) == 3
