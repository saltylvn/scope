"""Every deployment config's connector list passes the registry (build plan 3.10)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scope_connectors.registry import validate

CONFIGS = sorted((Path(__file__).resolve().parents[3] / "infra" / "config").glob("*.json"))


def test_there_is_at_least_one_config():
    assert CONFIGS


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.stem)
def test_config_connectors_validate(path):
    config = json.loads(path.read_text())
    assert validate(config["connectors"]), "a deployment must run at least one connector"
