"""Protocol check (build plan 8.1a): the SDK's own client talks to the running app over Streamable
HTTP on a local port, lists exactly the four tools and calls each one. No Node, no `npx`.

The app is stateless: no request carries or receives an `Mcp-Session-Id`, on the 2026-07-28
protocol and on the legacy (initialize-handshake) leg alike, so one Lambda function can answer.
"""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import uvicorn
from mcp import Client
from mcp_fixtures import ORGS, run

from scope_mcp.server import TOOL_NAMES, create_app

CALLS = {
    "get_business_snapshot": {"company_id": ORGS[0]},
    "get_metric": {"company_id": ORGS[1], "metric_id": "pace"},
    "list_insights": {"company_id": ORGS[2]},
    "get_client_health": {"company_id": ORGS[0]},
}


@pytest.fixture(scope="module")
def url(demo: Path) -> Iterator[str]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(demo), log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("the MCP app did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    server.should_exit = True
    thread.join(timeout=10)
    sock.close()


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_sdk_client_lists_and_calls_every_tool_over_http(url, mode):
    async def go():
        async with Client(url, mode=mode, cache=None) as client:
            tools = (await client.list_tools()).tools
            results = {name: await client.call_tool(name, args) for name, args in CALLS.items()}
            return client.protocol_version, tools, results

    version, tools, results = run(go)
    if mode == "auto":
        assert version == "2026-07-28"
    assert sorted(t.name for t in tools) == sorted(TOOL_NAMES)
    assert set(CALLS) == set(TOOL_NAMES)
    for name, result in results.items():
        assert not result.is_error, (name, result.content)
        assert isinstance(result.structured_content, dict), name


def test_invalid_input_is_rejected_over_http(url):
    async def go():
        async with Client(url, cache=None) as client:
            return await client.call_tool("get_business_snapshot", {"company_id": "someone-else"})

    assert run(go).is_error


def test_no_session_is_issued(url):
    """A legacy initialize gets no session id back: there is nothing to keep between requests."""
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "scope-test", "version": "0"},
        },
    }
    parts = urlsplit(url)
    conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=10)
    try:
        conn.request("POST", parts.path, body=json.dumps(body), headers=headers)
        response = conn.getresponse()
        response.read()
    finally:
        conn.close()
    assert response.status == 200
    assert response.getheader("mcp-session-id") is None
