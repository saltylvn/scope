"""The demo build the MCP server reads, built once per test session into a temporary folder."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp_fixtures import TODAY

from scope_pipeline.demo import build_demo


@pytest.fixture(scope="session")
def demo(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("mcp-demo")
    build_demo(seed=42, today=TODAY, out=out)
    return out
