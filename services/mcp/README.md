# Scope MCP server

Build plan 8.1a, design §11. Scope's own numbers for any MCP client: four read tools over the
seeded demo data, on the official MCP Python SDK (`mcp==2.3.0`), Streamable HTTP, protocol
`2026-07-28`.

| Tool | Returns | Built from |
|---|---|---|
| `get_business_snapshot` | Every metric's value, label, unit and period | `metrics.yaml` (same values as `snapshot.json`) |
| `get_metric` | One metric with its definition; `breakdown: true` adds the records behind it (up to `limit`, 1–100) | the metric's `sql` and `records` |
| `list_insights` | The insight cards | `scope_pipeline.insights` (same cards as `insights.json`) |
| `get_client_health` | Clients at risk and to watch, with reasons | `clients_at_risk`, `clients_to_watch` and their records |

- **Read-only.** No tool takes SQL or reaches an approval, store or connector; each is annotated
  read-only. Calling every tool leaves the data folder byte-for-byte unchanged (test).
- **Stateless.** `streamable_http_app(stateless_http=True, json_response=True)`: no session id is
  issued, so one Lambda function can answer (wiring it is a later task).
- **Validated input.** Company ids are limited to the seeded companies and metric ids to the
  catalogue; both are enums in the tool schemas. Unknown arguments are refused.

## Run it locally

```sh
make mcp-local            # http://127.0.0.1:8000/mcp (MCP_PORT=... to change)
```

## Tests

`uv run pytest services/mcp`: tool values against the demo build for all three companies,
invalid input, no writes, and a protocol test where the SDK's own client talks to the running
app over HTTP (2026-07-28 and the legacy handshake).

Not built yet: the other five tools of design §11, Lambda and CDK wiring, auth (8.2), the
public endpoint (8.3), the connect page (8.4).
