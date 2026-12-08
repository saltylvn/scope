# Architecture overview

One place to see how Scope is shaped and why. The full reasoning lives in the [design](../superpowers/specs/2026-12-02-scope-design.md); this page is the map. It is updated whenever the system's shape changes (AGENTS.md rule 13).

A checked picture of what is built today sits at the top of the README's "How it is built" ([how it is made and rebuilt](diagram/README.md)). Rebuild it when this page's container table changes.

The views loosely follow the C4 model (context, containers, components). Decisions are kept as a dated log, in the spirit of architecture decision records.

## 1. Context: who and what Scope talks to

```mermaid
flowchart LR
  OWNER[Owner and team] -->|web app| SCOPE[Scope<br/>one copy per client]
  OWNER -->|Slack| SCOPE
  SCOPE -->|read, and approved writes only| CRM[HubSpot / Pipedrive]
  SCOPE -->|model calls, budgeted| BEDROCK[Amazon Bedrock]
  AITOOLS[Client's AI tools] -->|MCP, read-only| SCOPE
  VISITOR[Hiring manager or prospect] -->|public demo, seeded data| DEMO[Scope demo]
```

## 2. Containers: what runs where

| Container | Technology | Responsibility | Built in |
|---|---|---|---|
| Web app | React, TypeScript, Vite, DuckDB-Wasm | Dashboards that query data in the browser | Phase 2 |
| Sync | Python on Lambda, connectors | Pull CRM records into the lake | Phase 3 (fixture in Phase 1) |
| Transform | Python on Lambda, DuckDB | Raw → common model → marts | Phase 3 (local in Phase 1) |
| Pipeline | Step Functions, EventBridge Scheduler | Nightly sync → transform → agents | Phase 3 |
| API | Python on Lambda, function URL behind CloudFront | Auth, pre-signed mart links, approvals | Phase 3 |
| Agents | Strands on Lambda, Bedrock | Findings, drafts, proposed actions | Phase 5 |
| Slack | Lambda receiver (public URL, Slack signature) + SQS with dead letters + worker | Bots that post, answer, and collect approvals | Phase 7 (built, not deployed) |
| MCP | Lambda function URL | Read-only metrics and insights for outside AI tools | Phase 8 |
| Data lake | S3 | `raw/`, `curated/`, `marts/` | Phase 3 |
| Operational store | DynamoDB, one provisioned table | Settings, approvals, audit log, spend counter | Phase 3 |

The full diagram is in [design §5](../superpowers/specs/2026-12-02-scope-design.md#5-architecture).

## 3. Components built so far

| Component | Where | Key idea |
|---|---|---|
| Common model | `services/common/scope_common/model.py` | Seven tables every CRM maps onto; the Parquet schema is generated from the typed model, so they cannot drift apart |
| Seed generator | `data/seed/scope_seed` | Three invented companies with planted problems; deterministic, so tests and the demo agree |
| Connectors | `services/connectors/scope_connectors` | One interface, a contract suite every connector must pass, and writes that need a matching human approval |
| CRM mapping | `services/connectors/scope_connectors/mapping` | HubSpot and Pipedrive shapes onto the common model; closed deals normalised the same way in both, so no query needs to know the CRM |
| Transforms | `data/sql/curated`, `data/sql/marts`, `services/pipeline/scope_pipeline/transform.py` | Plain SQL files run in order by DuckDB; the same files will run in Lambda (Phase 3) |
| Metric catalogue | `data/metrics.yaml`, `services/pipeline/scope_pipeline/metrics.py` | One definition per number, exported with references expanded so the browser runs the exact SQL the tests check |
| Cost guard | `infra/approved-services.json`, `infra/lib/approved-services.ts` | CI fails on any AWS resource outside the approved list |
| Web app | `apps/web` | One app, two builds: the public demo reads static files; a client build signs in and reads the API. Both query marts in the browser with DuckDB-Wasm |
| Operational store | `services/common/scope_common/store.py`, `table_schema.json` | One provisioned table; every screen's data is one Query; keys and capacity shared with the CDK stack ([key design](operational-table.md)) |
| Connector registry | `services/connectors/scope_connectors/registry.py` | Each connector type is one entry with a `kind` and capabilities; a deployment's config is validated against it in CI |
| Pipeline functions | `services/pipeline/scope_pipeline/{sync,lake,lambdas}.py` | Sync takes a resumable daily snapshot; transform and metrics run the same code as the demo build, so a deployment's numbers equal the demo's |
| API | `services/api/scope_api` | Checks the Cognito token and role, serves small JSON and 5-minute links to the marts |
| Backend stack | `infra/lib/scope-stack.ts`, `infra/config/*.json` | Lake, table, functions, nightly workflow, sign-in, app and API behind one CloudFront distribution |
| Ask-your-data | `data/metrics.yaml` (`views:`), `data/ask/`, `services/pipeline/scope_pipeline/{ask,ask_rules}.py`, `services/agents/scope_agents/analyst.py`, `apps/web/src/data/ask.ts` | Seven approved views ([generated doc](ask-views.md)); a guard that parses SQL into DuckDB's syntax tree and allows only a single SELECT over those views, with allowlisted functions; a sealed in-memory database with no file or network access, a row limit and a timeout. Reviewed questions answer by rules (browser and server agree on all 20 benchmark questions); the Analyst model only answers the rest, and its figure must appear in a query that ran |
| Slack | `services/slack/scope_slack/`, `services/slack/manifest.yaml`, `docs/runbooks/slack.md` | Receiver checks Slack's signature and queues; the worker dedupes by event id, answers mentions through the Analyst, takes approvals from leads and owners only, and chimes in only where a channel allows it. Calls only `chat.postMessage`, `chat.postEphemeral` and `chat.update`; never reads channel history. Thread context and caps live in the operational table and expire |

## 4. Quality goals, in priority order

1. **Trust:** no write without a recorded approval; every number traces to its records ([anti-goals](../superpowers/specs/2026-12-02-scope-design.md#2-goals-non-goals-anti-goals)).
2. **Cost:** self-sustaining on always-free allowances; out-of-pocket under $25 a year ([§18](../superpowers/specs/2026-12-02-scope-design.md#18-cost-guardrails)).
3. **Explainability:** plain-language output; the owner can explain every service.
4. **Portability:** one template per client account; one connector interface per CRM.
5. **Performance:** dashboards respond instantly by querying in the browser.

## 5. Seams left for later

| Seam | What it makes easy later |
|---|---|
| `CrmConnector` interface + contract suite | A new CRM is one new class that passes the existing tests |
| `org_id` on every row | Multi-tenant hosting (approach C in design §4.1) without a data migration |
| `ChatAdapter` | Microsoft Teams or Google Chat alongside Slack |
| Model tiers in configuration | Switching model or provider without code changes |
| `DataSource` in the web app | The same screens over demo files or a live deployment |
| Connector registry (`kind` + capabilities) | A client's accounting or ticketing system joins without touching sync ([design §7.1](../superpowers/specs/2026-12-02-scope-design.md#71-extensibility-plug-in-points)) |
| Tool registry for agents | New agent tools, including an outside MCP server's tools, without changing the runner |
| MCP client and MCP-backed connector | Plugging in a client's existing MCP servers, still behind the approval queue |

## 6. Decisions

Dated and attributed (owner or builder) in [design §23](../superpowers/specs/2026-12-02-scope-design.md#23-decision-log). Each phase review links the decisions made during that phase.
