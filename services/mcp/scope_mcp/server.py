"""Scope's MCP server (build plan 8.1a, design §11): four read tools over the seeded demo data.

Built on the official MCP Python SDK (`mcp` 2.3.0, verified 2026-12-07 in SLTY-40), speaking
Streamable HTTP on protocol 2026-07-28. The app is **stateless** (`stateless_http=True`, JSON
responses): no session is stored between requests, so one Lambda function can answer later.

Rules every tool keeps:

- Read-only. No tool takes SQL, creates an action or changes anything; each is annotated
  read-only.
- Numbers come from the metric catalogue and the app's own modules, never computed here.
- Inputs are validated by pydantic before a tool runs: company ids are limited to the seeded
  companies and metric ids to `data/metrics.yaml`, both advertised as enums in the schema.
"""

# No `from __future__ import annotations`: the SDK reads the tool signatures at runtime, and
# they name types built inside create_server.

import inspect
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.context import CallNext, HandlerResult, ServerMiddleware, ServerRequestContext
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field
from starlette.applications import Starlette

from .data import DemoData

TOOL_NAMES = ("get_business_snapshot", "get_metric", "list_insights", "get_client_health")
MAX_RECORDS = 100

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

INSTRUCTIONS = (
    "Scope's numbers for a small business: headline metrics, insight cards and client health, "
    "computed from one reviewed metric catalogue. This endpoint serves three invented demo "
    "companies. Every tool is read-only."
)


class StrictArguments(ServerMiddleware[Any]):
    """Refuses a tool call that carries an argument the tool does not take. The SDK would drop
    it silently; a client that misspells `breakdown` should hear about it instead."""

    def __init__(self, allowed: Mapping[str, frozenset[str]]):
        self.allowed = allowed

    async def __call__(
        self, ctx: ServerRequestContext[Any, Any], call_next: CallNext
    ) -> HandlerResult:
        if ctx.method == "tools/call" and ctx.params:
            name, args = ctx.params.get("name"), ctx.params.get("arguments") or {}
            if isinstance(name, str) and name in self.allowed and isinstance(args, dict):
                unknown = sorted(set(args) - self.allowed[name])
                if unknown:
                    message = (
                        f"{name} does not take {', '.join(unknown)}. "
                        f"Arguments: {', '.join(sorted(self.allowed[name]))}"
                    )
                    return CallToolResult(
                        content=[TextContent(type="text", text=message)], is_error=True
                    )
        return await call_next(ctx)


def create_server(root: Path) -> MCPServer:
    data = DemoData(root)
    company_ids = tuple(sorted(data.companies))
    metric_ids = tuple(data.catalogue.metrics)
    with_records = tuple(m.id for m in data.catalogue.metrics.values() if m.records)

    # Literal types built from the data: pydantic refuses anything else, and the schema lists
    # the choices so a client can offer them.
    company_type: Any = Literal[company_ids]  # type: ignore[valid-type]
    metric_type: Any = Literal[metric_ids]  # type: ignore[valid-type]
    CompanyId = Annotated[  # noqa: N806
        company_type, Field(description="One of the seeded demo companies.")
    ]

    server = MCPServer(name="scope", instructions=INSTRUCTIONS)

    @server.tool(
        title="Business snapshot",
        description="The headline numbers for one company: every metric in Scope's catalogue "
        "as of the latest build, with its label, unit and period.",
        annotations=READ_ONLY,
    )
    def get_business_snapshot(company_id: CompanyId) -> dict[str, Any]:
        return data.snapshot(company_id)

    @server.tool(
        title="One metric",
        description="One metric from Scope's catalogue with its definition. Set breakdown to "
        "true for the records behind the number (deals, leads or clients).",
        annotations=READ_ONLY,
    )
    def get_metric(
        company_id: CompanyId,
        metric_id: Annotated[metric_type, Field(description="A metric id from the catalogue.")],
        breakdown: Annotated[
            bool, Field(description="Include the records behind the number.")
        ] = False,
        limit: Annotated[
            int, Field(ge=1, le=MAX_RECORDS, description="Most records to return.")
        ] = 25,
    ) -> dict[str, Any]:
        if breakdown and metric_id not in with_records:
            raise ToolError(
                f"{metric_id!r} has no breakdown. Metrics with one: {', '.join(with_records)}"
            )
        return data.metric(company_id, metric_id, breakdown, limit)

    @server.tool(
        title="Insight cards",
        description="The current insight cards (pace, pipeline hygiene, speed to lead, client "
        "health, the week's biggest change), each with its number, reason and next step.",
        annotations=READ_ONLY,
    )
    def list_insights(company_id: CompanyId) -> dict[str, Any]:
        return data.insights(company_id)

    @server.tool(
        title="Client health",
        description="Clients at risk and to watch, with the reasons for each and any upcoming "
        "renewal.",
        annotations=READ_ONLY,
    )
    def get_client_health(company_id: CompanyId) -> dict[str, Any]:
        return data.client_health(company_id)

    tools = (get_business_snapshot, get_metric, list_insights, get_client_health)
    allowed = {fn.__name__: frozenset(inspect.signature(fn).parameters) for fn in tools}
    server.middleware.append(StrictArguments(allowed))
    return server


def create_app(root: Path) -> Starlette:
    """The ASGI app: Streamable HTTP at `/mcp`, stateless, JSON responses."""
    return create_server(root).streamable_http_app(stateless_http=True, json_response=True)
