import pytest
from contract import ConnectorContract

from scope_connectors.fixture import FixtureConnector
from scope_seed import generate
from scope_seed.profiles import PROFILES

TODAY = __import__("datetime").date(2026, 12, 2)


@pytest.fixture(scope="session")
def seed_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("seed")
    generate(seed=42, today=TODAY, out=out)
    return out


@pytest.fixture(params=[p.org_id for p in PROFILES])
def connector(request, seed_dir):
    return FixtureConnector(seed_dir / request.param)


class TestFixtureConnector(ConnectorContract):
    pass


def test_fixture_serves_the_seeded_files_unchanged(seed_dir):
    hub = FixtureConnector(seed_dir / "lumen-lark-creative")
    pipe = FixtureConnector(seed_dir / "cedar-pine-home")
    assert hub.source_system == "hubspot" and "deals" in hub.objects
    assert pipe.source_system == "pipedrive" and "deal_flow" in pipe.objects


def test_fixture_writes_never_touch_the_seed_files(seed_dir):
    before = {p: p.read_bytes() for p in seed_dir.rglob("*.gz")}
    hub = FixtureConnector(seed_dir / "lumen-lark-creative")
    from contract import a_task, approve

    hub.execute_write(approve(a_task(hub)))
    assert {p: p.read_bytes() for p in seed_dir.rglob("*.gz")} == before


def test_missing_directory_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        FixtureConnector(tmp_path / "nope")
