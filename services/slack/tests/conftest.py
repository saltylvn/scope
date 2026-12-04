"""Fixtures for the Slack tests (helpers live in slack_fixtures.py)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pipeline_fixtures import TODAY
from slack_fixtures import CHAN, LEAD, MEMBER, ORG, TEAM, Clock, Recorder, make_worker

from scope_common.store import OpsStore
from scope_pipeline.demo import build_demo
from scope_slack.config import SlackConfig
from scope_slack.worker import Worker


@pytest.fixture(scope="session")
def demo_root(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("slack-demo")
    build_demo(seed=42, today=TODAY, out=out)
    return out


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(table) -> OpsStore:
    s = OpsStore(table, ORG)
    s.put_user("sub-lead", "lee@example.com", "lead")
    s.put_user("sub-member", "max@example.com", "member")
    return s


@pytest.fixture
def config() -> SlackConfig:
    return SlackConfig(
        team_id=TEAM,
        bot_user="U0BOT",
        post_to={"review": CHAN, "findings": CHAN, "leads": CHAN},
        channels={CHAN: {"chime_in": True, "daily_cap": 2}},
        people={LEAD: "sub-lead", MEMBER: "sub-member"},
    )


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def worker(table, store, config, recorder, clock) -> Worker:
    return make_worker(table, store, config, recorder, clock)
