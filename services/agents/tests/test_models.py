"""Model tiers and the approved list (build plan 5.1, design 9.5 layers 1 and 6)."""

from __future__ import annotations

import json

import pytest
from strands import Agent, tool

from scope_agents.models import (
    APPROVED_FILE,
    ModelNotApproved,
    ModelSettings,
    OutOfReplies,
    RecordedModel,
    approved,
    build_model,
)


def test_tiers_resolve_to_cheap_approved_models():
    s = ModelSettings()
    assert s.resolve("small") == ("us.amazon.nova-micro-v1:0", 1000)
    assert s.resolve("main") == ("us.amazon.nova-lite-v1:0", 900)


def test_only_geo_profiles_and_low_prices_are_approved():
    a = approved()
    for model_id, price in a.prices.items():
        assert model_id.startswith("us."), "geo profiles only, never global."
        assert price.output_per_million <= 3.0, f"{model_id} is not a low-cost model"


def test_a_model_outside_the_list_is_refused():
    with pytest.raises(ModelNotApproved):
        ModelSettings(main="us.anthropic.claude-opus-4-5-v1:0").resolve("main")
    with pytest.raises(ModelNotApproved):
        build_model(ModelSettings(provider="bedrock", small="amazon.titan-text"), "small")


def test_tiers_can_be_repointed_inside_the_list():
    s = ModelSettings(main="us.amazon.nova-2-lite-v1:0", max_tokens_main=500)
    assert s.resolve("main") == ("us.amazon.nova-2-lite-v1:0", 500)


def test_bedrock_provider_builds_without_calling(monkeypatch):
    m = build_model(ModelSettings(provider="bedrock"), "small")
    assert m.get_config()["model_id"] == "us.amazon.nova-micro-v1:0"
    assert m.get_config()["max_tokens"] == 1000


def test_recorded_model_drives_a_strands_tool_loop():
    @tool
    def get_number(name: str) -> str:
        """Use when you need a number by name."""
        return f"{name}=7"

    m = RecordedModel([{"tool": "get_number", "input": {"name": "x"}}, {"text": "x is 7"}])
    agent = Agent(model=m, tools=[get_number], callback_handler=None)
    assert str(agent("what is x?")).strip() == "x is 7"
    assert len(m.calls) == 2 and m.calls[0].tool_names == ["get_number"]
    assert "x=7" in json.dumps(m.calls[1].messages)


def test_recorded_model_fails_loudly_when_out_of_replies():
    agent = Agent(model=RecordedModel([]), callback_handler=None)
    with pytest.raises(OutOfReplies):
        agent("hello")


def test_approved_file_is_the_one_infra_reads():
    raw = json.loads(APPROVED_FILE.read_text())
    assert set(raw["tiers"]) == {"small", "main"}
