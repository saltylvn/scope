"""The four read tools (build plan 8.1a, design §11), called through the SDK's in-process client.

Every number must equal what the demo build already wrote (`snapshot.json`, `insights.json`):
the server chooses no numbers of its own (AGENTS.md rule 3).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp_fixtures import ORGS, run, tree_digest

from scope_mcp.server import TOOL_NAMES, create_server
from scope_pipeline.metrics import load as load_metrics


@pytest.fixture(scope="module")
def server(demo: Path):
    return create_server(demo)


def call(server, name: str, args: dict[str, Any]):
    async def go():
        async with Client(server, cache=None) as client:
            return await client.call_tool(name, args)

    return run(go)


def ok(server, name: str, args: dict[str, Any]) -> dict[str, Any]:
    result = call(server, name, args)
    assert not result.is_error, result.content
    assert isinstance(result.structured_content, dict)
    return result.structured_content


def snapshot(demo: Path, org: str) -> dict[str, Any]:
    return json.loads((demo / org / "snapshot.json").read_text())


# ---------------------------------------------------------------- same numbers as the app


@pytest.mark.parametrize("org", ORGS)
def test_business_snapshot_matches_python_snapshot(server, demo, org):
    out = ok(server, "get_business_snapshot", {"company_id": org})
    expected = snapshot(demo, org)
    assert out["company_id"] == org
    assert out["as_of"] == expected["as_of"]
    assert out["quarter"] == expected["quarter"]
    values = {m["id"]: m["value"] for m in out["metrics"]}
    assert values == expected["metrics"]
    catalogue = load_metrics()
    for m in out["metrics"]:
        assert m["label"] == catalogue.metrics[m["id"]].label
        assert m["unit"] == catalogue.metrics[m["id"]].unit


@pytest.mark.parametrize("org", ORGS)
def test_get_metric_matches_python_snapshot_for_every_metric(server, demo, org):
    expected = snapshot(demo, org)["metrics"]
    for metric_id, value in expected.items():
        out = ok(server, "get_metric", {"company_id": org, "metric_id": metric_id})
        assert out["metric"] == metric_id
        assert out["value"] == value
        assert "records" not in out


@pytest.mark.parametrize("org", ORGS)
def test_get_metric_breakdown_is_the_metric_records_query(server, demo, org):
    from scope_pipeline.metrics import marts_connection

    con = marts_connection(demo / org / "marts")
    try:
        rows = load_metrics().records(con, "open_pipeline")
    finally:
        con.close()
    out = ok(
        server,
        "get_metric",
        {"company_id": org, "metric_id": "open_pipeline", "breakdown": True},
    )
    assert out["value"] == snapshot(demo, org)["metrics"]["open_pipeline"]
    assert out["total_records"] == len(rows)
    assert [r["id"] for r in out["records"]] == [r["id"] for r in rows][: len(out["records"])]
    assert sum(r["amount"] for r in out["records"]) == pytest.approx(
        sum(float(r["amount"]) for r in rows[: len(out["records"])])
    )


@pytest.mark.parametrize("org", ORGS)
def test_list_insights_matches_insights_json(server, demo, org):
    expected = json.loads((demo / org / "insights.json").read_text())
    out = ok(server, "list_insights", {"company_id": org})
    assert out["as_of"] == expected["as_of"]
    assert out["cards"] == expected["cards"]


@pytest.mark.parametrize("org", ORGS)
def test_client_health_matches_metrics_and_lists_reasons(server, demo, org):
    expected = snapshot(demo, org)["metrics"]
    out = ok(server, "get_client_health", {"company_id": org})
    assert out["at_risk"]["count"] == expected["clients_at_risk"]
    assert out["to_watch"]["count"] == expected["clients_to_watch"]
    assert len(out["at_risk"]["clients"]) == expected["clients_at_risk"]
    assert len(out["to_watch"]["clients"]) == expected["clients_to_watch"]
    for group in ("at_risk", "to_watch"):
        for client in out[group]["clients"]:
            assert client["reasons"], f"{client['name']} has no reasons"


def test_planted_drifting_clients_show_up(server):
    """The seed plants at-risk and drifting clients, so the tool cannot pass by returning none."""
    outs = [ok(server, "get_client_health", {"company_id": org}) for org in ORGS]
    assert sum(o["at_risk"]["count"] for o in outs) > 0
    assert sum(o["to_watch"]["count"] for o in outs) > 0


# ---------------------------------------------------------------- invalid input is rejected


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("get_business_snapshot", {"company_id": "acme-real-client"}),
        ("get_business_snapshot", {"company_id": "../lumen-lark-creative"}),
        ("get_business_snapshot", {}),
        ("list_insights", {"company_id": "LUMEN-LARK-CREATIVE"}),
        ("get_client_health", {"company_id": 42}),
        ("get_metric", {"company_id": "lumen-lark-creative"}),
        ("get_metric", {"company_id": "nope", "metric_id": "pace"}),
        ("get_metric", {"company_id": "lumen-lark-creative", "metric_id": "pace", "limit": 0}),
        ("get_metric", {"company_id": "lumen-lark-creative", "metric_id": "pace", "limit": 500}),
        ("get_metric", {"company_id": "lumen-lark-creative", "metric_id": "pace", "extra": 1}),
    ],
)
def test_invalid_input_is_rejected(server, name, args):
    result = call(server, name, args)
    assert result.is_error


def test_unknown_metric_gives_a_clear_error(server):
    result = call(server, "get_metric", {"company_id": ORGS[0], "metric_id": "revenue_magic"})
    assert result.is_error
    text = " ".join(getattr(c, "text", "") for c in result.content)
    assert "revenue_magic" in text
    assert "won_revenue_qtd" in text  # names the valid choices


def test_breakdown_on_a_metric_without_records_is_a_clear_error(server):
    result = call(
        server, "get_metric", {"company_id": ORGS[0], "metric_id": "pace", "breakdown": True}
    )
    assert result.is_error
    text = " ".join(getattr(c, "text", "") for c in result.content)
    assert "pace" in text
    assert "open_pipeline" in text


def test_company_ids_are_limited_to_the_seeded_companies(server):
    async def go():
        async with Client(server, cache=None) as client:
            return (await client.list_tools()).tools

    for tool in run(go):
        schema = tool.input_schema["properties"]["company_id"]
        assert sorted(schema["enum"]) == sorted(ORGS), tool.name


# ---------------------------------------------------------------- no tool can write


def test_exactly_the_four_tools_all_read_only(server):
    async def go():
        async with Client(server, cache=None) as client:
            return (await client.list_tools()).tools

    tools = run(go)
    assert sorted(t.name for t in tools) == sorted(TOOL_NAMES)
    assert len(tools) == 4
    for t in tools:
        assert t.annotations is not None
        assert t.annotations.read_only_hint is True, t.name
        assert t.annotations.destructive_hint is False, t.name
        assert t.annotations.open_world_hint is False, t.name


def test_calling_every_tool_changes_no_file(server, demo):
    before = tree_digest(demo)
    for org in ORGS:
        ok(server, "get_business_snapshot", {"company_id": org})
        ok(server, "get_metric", {"company_id": org, "metric_id": "stale_deals", "breakdown": True})
        ok(server, "list_insights", {"company_id": org})
        ok(server, "get_client_health", {"company_id": org})
    assert tree_digest(demo) == before


def test_server_code_never_reaches_a_write_path():
    """The package imports nothing that proposes, approves, executes or stores."""
    source = "\n".join(
        p.read_text() for p in (Path(__file__).parents[1] / "scope_mcp").glob("*.py")
    )
    for forbidden in (
        "execute_write",
        "Approvals",
        "propose",
        "scope_common.store",
        "boto3",
        "put_item",
        "scope_connectors",
        "write_text",
        "write_bytes",
    ):
        assert forbidden not in source, forbidden


def test_tools_take_no_sql(server):
    async def go():
        async with Client(server, cache=None) as client:
            return (await client.list_tools()).tools

    for tool in run(go):
        assert "sql" not in json.dumps(tool.input_schema).lower(), tool.name
