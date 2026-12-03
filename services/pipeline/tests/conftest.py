"""The demo build and the seed's ground truth, built once per test session."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pipeline_fixtures import ORGS, TODAY

from scope_pipeline.demo import build_demo


@pytest.fixture(scope="session")
def demo(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("demo")
    started = time.monotonic()
    build_demo(seed=42, today=TODAY, out=out)
    elapsed = time.monotonic() - started
    assert elapsed < 30, f"demo build took {elapsed:.1f}s"
    return out


@pytest.fixture(scope="session")
def truth(tmp_path_factory):
    """Ground truth and mapped rows, rebuilt independently of the transforms."""
    from scope_connectors.mapping import map_company
    from scope_seed import generate

    out = tmp_path_factory.mktemp("seed")
    generate(seed=42, today=TODAY, out=out)
    synced = datetime.combine(TODAY, datetime.min.time(), tzinfo=UTC) + timedelta(hours=6)
    return {
        org: {
            "tables": map_company(out / org, synced),
            "planted": json.loads((out / org / "truth.json").read_text())["planted"],
        }
        for org in ORGS
    }
