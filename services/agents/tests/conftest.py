"""The demo marts and the seed's planted problems, built once per session for agent tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pipeline_fixtures import TODAY

from scope_agents.actions import Approvals
from scope_agents.tools import RunContext
from scope_common.store import OpsStore
from scope_pipeline.demo import build_demo
from scope_pipeline.metrics import load, marts_connection

ORG = "cedar-pine-home"


@pytest.fixture(scope="session")
def demo_root(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("agents-demo")
    build_demo(seed=42, today=TODAY, out=out)
    return out


@pytest.fixture(scope="session")
def planted(tmp_path_factory) -> dict:
    from scope_seed import generate

    out = tmp_path_factory.mktemp("agents-seed")
    generate(seed=42, today=TODAY, out=out)
    return json.loads((out / ORG / "truth.json").read_text())["planted"]


@pytest.fixture
def store(table) -> OpsStore:
    return OpsStore(table, ORG)


@pytest.fixture
def ctx(demo_root, store) -> RunContext:
    reviews = json.loads((demo_root / ORG / "reviews.json").read_text())
    return RunContext(
        org_id=ORG,
        agent_id="",
        run_id="run-1",
        catalogue=load(),
        con=marts_connection(demo_root / ORG / "marts"),
        approvals=Approvals(store),
        review=reviews[0],
    )
