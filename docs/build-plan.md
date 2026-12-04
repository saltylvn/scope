# Scope — Build Plan

Read `docs/superpowers/specs/2026-12-02-scope-design.md` first. This plan turns that design into ten phases. Each phase ends with something that works in the public demo and a short AWS learning track for the owner (`docs/aws-mentorship.md`).

## How to work this plan

Every task group goes through plan → design → build → test → ship → review ([engineering process](engineering-process.md)).

- Do phases in order. Inside a phase, do tasks in order unless marked *(parallel)*.
- One branch and one pull request per task group. Never commit to `main` directly.
- Write the test first. A task is done when its acceptance checks pass in CI, not when the code exists.
- Before using any SDK, API, or price from memory, check current documentation. Items marked **(verify)** in the design must be checked the first time they are touched, and the design updated with what you found.
- If a task needs an AWS service that is not on the approved list in `infra/approved-services.json`, stop and ask the owner.
- If a task would cost money beyond model tokens and a few cents of S3, stop and ask the owner.
- At the end of each phase: update the cost estimate (design section 18), update `docs/STATUS.md`, write the phase review in `docs/reviews/`, and prompt the owner to write their portfolio note.

## Repository layout

```
apps/web/                 React + TypeScript + Vite app
services/
  common/                 shared Python: models, metrics loader, ddb, logging
  connectors/             CrmConnector interface, fixture, hubspot, pipedrive
  pipeline/               sync, transform (DuckDB), metrics, Step Functions handlers
  agents/                 Strands runner, agent library definitions, tools
  api/                    API Lambda
  slack/                  Slack receiver and worker, ChatAdapter
  mcp/                    MCP server Lambda
data/
  seed/                   deterministic generator and company profiles
  sql/                    transforms: curated/*.sql, marts/*.sql
  metrics.yaml            the single definition of every metric
infra/                    CDK app (TypeScript), client configs, approved-services.json
docs/                     design, this plan, mentorship, runbooks, STATUS.md
.github/workflows/        CI, demo deploy, client release
```

---

## Phase 0 — Foundations

**Goal:** a safe AWS account, an empty but deployable project, and CI that guards cost.

| # | Task | Acceptance check |
|---|---|---|
| 0.1 | Owner: create or confirm a Paid-plan AWS account; root MFA; IAM Identity Center user; no root access keys | Owner signs in through Identity Center; root has MFA |
| 0.2 | Owner + builder: budgets per design section 18 guardrail 1 (annual net $25, annual gross credits + $25, monthly gross $10) and the Paid-plan spend limit as a backstop, alerts to the owner's email | Test alert received |
| 0.3 | Scaffold the repository layout above; Python tooling (uv, ruff, pytest); Node tooling (pnpm, eslint, vitest) | `make check` passes locally and in CI |
| 0.4 | CDK app with one empty stack; `cdk bootstrap` in `us-east-2` | `cdk synth` in CI; `cdk deploy` then `cdk destroy` leaves nothing behind |
| 0.5 | `infra/approved-services.json` and a CI step that fails if the synthesized template contains a resource type outside it | CI fails on a test branch that adds a NAT gateway |
| 0.6 | GitHub Actions OIDC role for deploys; no stored AWS keys | Workflow deploys the empty stack |
| 0.7 | `docs/STATUS.md` with the phase checklist | File exists and is linked from README |

**Demo outcome:** none yet. **Learning:** track 0.

## Phase 1 — Seeded data and the common model

**Goal:** three believable companies and every metric computed locally with DuckDB. No AWS needed.

| # | Task | Acceptance check |
|---|---|---|
| 1.1 | Common model as typed Python models and Parquet schemas (design 6.1) | Schema tests pass |
| 1.2 | Seed generator: marketing agency and IT managed services (HubSpot-shaped raw files), home services (Pipedrive-shaped). Deterministic by seed; dates relative to run date; realistic problems planted (stale deals, slow lead responses, a client going quiet) | Same seed gives identical output; each planted problem is present |
| 1.3 | `CrmConnector` interface and the fixture connector | Contract tests pass against the fixture |
| 1.4 | Mapping from each raw shape to the common model | Row counts and spot values match the generator's ground truth |
| 1.5 | `data/sql/curated` and `data/sql/marts` transforms, run in order by a small runner | Marts build in under 30 seconds; each mart under 5 MB |
| 1.6 | `data/metrics.yaml` and a loader; metrics for pipeline, win rate, pace, speed-to-lead, client health | Each metric has a test against hand-calculated values |

**Demo outcome:** `make demo-data` writes marts to `dist/demo/`. **Learning:** track 1.

## Phase 2 — Public demo, version 1

**Goal:** the React app live on the internet over seeded data, at near-zero cost.

| # | Task | Acceptance check |
|---|---|---|
| 2.1 | App shell: routing, layout, company switcher, demo banner | Loads in under 3 seconds on a cold cache |
| 2.2 | `DataSource` abstraction with the demo implementation; DuckDB-Wasm loaded in a worker; marts registered from fetched bytes | Works in Chrome, Safari, and Firefox |
| 2.3 | Screens: Overview, Pipeline, Leads, Clients, each reading metrics through one hook | Numbers match the Phase 1 tests |
| 2.4 | Every number drills down to the records behind it | Clicking a figure lists its rows |
| 2.5 | CDK: private S3 web bucket, CloudFront with origin access control, flat-rate Free plan if the account qualifies **(verify)** | Site reachable over HTTPS; bucket not publicly readable |
| 2.6 | Workflow: build marts, build app, upload, invalidate | Push to `main` updates the demo |
| 2.7 | Architecture page with the diagram and free-tier budget | Page renders |

**Demo outcome:** a public URL the owner can share. **Learning:** track 2.

## Phase 3 — Backend core

**Goal:** the same app running as a real deployment: sign-in, API, lake, and nightly pipeline in AWS.

| # | Task | Acceptance check |
|---|---|---|
| 3.1 | S3 data bucket with lifecycle rule for `raw/` (90 days) | Objects expire in a test prefix |
| 3.2 | DynamoDB single table, provisioned, fixed capacity inside 25/25; key design documented | Access-pattern tests pass against DynamoDB Local |
| 3.3 | DuckDB packaged for Lambda; transform function reads and writes S3 (copies to `/tmp` rather than `httpfs`, design §23, 2026-12-02) | Function builds marts from seeded raw files in S3 |
| 3.4 | Sync function running the fixture connector into `raw/` | Raw files land with correct partitions |
| 3.5 | Step Functions Standard workflow: sync → transform → metrics → notify; EventBridge Scheduler nightly | One execution succeeds; transitions per run recorded in STATUS |
| 3.6 | Cognito user pool (Essentials), hosted sign-in, roles owner/lead/member | Sign-in works; role claim present |
| 3.7 | API function behind a function URL and CloudFront; verifies token and role; issues pre-signed mart links | Unauthenticated call returns 401; member cannot reach owner routes |
| 3.8 | `DataSource` client implementation; Settings screen with system health | Signed-in user sees the same dashboards from the deployed lake |
| 3.9 | Reserved concurrency, 14-day log retention, error alarms on every function | CDK assertions test these on all functions |
| 3.10 | Connector registry (design 7.1, plug-in point 1): each connector declares `kind` and capabilities; the client configuration selects connectors; sync reads the registry | Adding a connector is one registry entry; an unknown or disabled connector in config fails validation |

**Demo outcome:** a private "client-style" deployment beside the public demo. **Learning:** track 3.

## Phase 4 — Insights complete

| # | Task | Acceptance check |
|---|---|---|
| 4.1 | Goals: entry in Settings, stored in DynamoDB, used by pace | Changing a goal changes the gauge |
| 4.2 | Forecast and gap view from historical stage-to-win rates | Matches hand calculation on seeded data |
| 4.3 | Speed-to-lead with configurable target and business hours | Planted slow leads appear in the waiting list |
| 4.4 | Client health score with listed reasons; renewals view | The planted quiet client is red with the right reasons |
| 4.5 | Insight cards written by the pipeline to DynamoDB and shown on Overview | Cards appear after a pipeline run |
| 4.6 | AI readiness check: five SQL-scored areas, report page, recommended agents (text is rule-based for now) | Each seeded company gets a different, explainable score |
| 4.7 | Weekly review page from rule-based comparisons (narrative comes in Phase 5) | Review lists the top changes week over week |

**Demo outcome:** all four insights and the readiness check visible. **Learning:** track 4.

## Phase 5 — Agents, approvals, and hours saved

| # | Task | Acceptance check |
|---|---|---|
| 5.1 | Model access through Strands with `small` and `main` tiers from configuration; owner enables model access in Bedrock; IAM allows only the approved low-cost model ARNs (design 9.5 layer 1); recorded-reply test double and optional local Ollama provider (layer 6) | A smoke test calls each tier; a test proves a non-approved model ID is denied; the rest of the suite makes no Bedrock calls |
| 5.2 | Token budget: counter in DynamoDB with worst-case reservation before every call, `max_tokens` and step limits, alert at 80%, rule-based fallback at 100%; Bedrock-only AWS Budget with a deny action (layers 2, 3, 5) | Tests cover under, near, and over budget, and a call that would cross it is never made |
| 5.3 | Agent definition schema and the shared runner; run history in DynamoDB | A definition file alone is enough to add an agent |
| 5.4 | Tool registry (design 7.1, plug-in point 2) with `get_metric`, `list_records`, `propose_action`; no tool can write outside the approval path | A test proves `execute_write` rejects unapproved actions |
| 5.5 | Approval queue: proposed action model, API routes, Approvals screen, audit log | Approve, reject, and edit all recorded with who and when |
| 5.6 | Pipeline hygiene agent | Planted stale deals produce proposed follow-ups |
| 5.7 | Briefing agent writes the weekly review narrative from the Phase 4 comparisons | Every claim in the narrative maps to a metric value |
| 5.8 | Lead watch and client watch agents | Alerts raised for planted cases |
| 5.9 | Agents screen: catalogue, on/off, settings, autonomy, run history | Turning an agent off stops its next run |
| 5.10 | Hours-saved tracker with editable assumptions | Totals equal the sum of recorded actions |
| 5.11 | Demo: scheduled job pre-generates agent output for the three companies at fixed cost, in batch mode where available (layer 4) | Demo shows agent output with no live model calls; yearly estimate recorded in STATUS |
| 5.12 | MCP client (design 7.1, plug-in point 3): allowlisted outside MCP servers per client; their tools join the tool registry read-only; write tools become proposed actions; output passed as quoted data | A test MCP server's write tool produces a proposed action, never a write; a server not on the allowlist is refused; an injected instruction in tool output changes nothing |

**Demo outcome:** agents visibly doing work, with approvals. **Learning:** track 5.

## Phase 6 — Ask-your-data

| # | Task | Acceptance check |
|---|---|---|
| 6.1 | Approved views and a schema description generated from `metrics.yaml` | Views documented automatically |
| 6.2 | SQL guard: single read-only SELECT, approved views only, row limit, timeout | A test suite of hostile inputs is all rejected |
| 6.3 | Analyst agent and Ask screen showing figure, period, and query | 20 benchmark questions answered correctly on seeded data |
| 6.4 | Demo: global daily cap with worked examples when reached | Cap enforced in a test |

**Learning:** track 6.

## Phase 7 — Slack

| # | Task | Acceptance check |
|---|---|---|
| 7.1 | `ChatAdapter` interface and Slack implementation; app manifest in the repository | Manifest installs in the owner's workspace |
| 7.2 | Receiver function: signature check, enqueue, reply inside 3 seconds; worker on SQS with a dead-letter queue | Replayed and forged requests rejected |
| 7.3 | Personas per agent (`chat:write.customize`, verified 2026-12-04) | Posts show per-agent names |
| 7.4 | Scheduled posts: Monday review, nightly findings, lead alerts to configured channels | Posts arrive on schedule |
| 7.5 | Mentions answered by the Analyst in thread | Benchmark questions work from Slack |
| 7.6 | Approvals with buttons; decisions sync with the app | Approving in Slack updates the Approvals screen |
| 7.7 | Chime-in: per-channel switch, two-stage gate, thread-only, caps, "not helpful" mute | Tests cover each rule; no call to `conversations.history` anywhere |
| 7.8 | Demo: rendered Slack-style thread view from real bot output | Visible in the public demo |
| 7.9 | Owner: read Slack's API terms and record the answer to risk R1 in the design | Design updated |

**Learning:** track 7.

## Phase 8 — MCP server

| # | Task | Acceptance check |
|---|---|---|
| 8.1 | MCP function on the current specification with the official Python SDK **(verify version)**; tools from design section 11 | Passes the MCP Inspector |
| 8.2 | Bearer-token auth for client deployments | Calls without a valid token rejected |
| 8.3 | Public read-only demo endpoint over seeded data with a concurrency ceiling | Works from Claude and one other MCP client |
| 8.4 | "Connect your AI tool" page in the app | Instructions verified by following them |

**Learning:** track 8.

## Phase 9 — Live CRMs

| # | Task | Acceptance check |
|---|---|---|
| 9.1 | HubSpot connector: Service Key auth **(verify)**, `check_access`, paged backfill, incremental pull, rate-limit backoff | Runs against a free HubSpot developer test account |
| 9.2 | HubSpot writes for the hygiene agent (tasks, notes, deal updates) through the approval path | Approved action appears in HubSpot; rejected one does not |
| 9.3 | Connection setup in Settings and the Parameter Store setup script | Key never appears in logs or the repository |
| 9.4 | Pipedrive connector, read path then writes | Same contract tests as HubSpot pass |
| 9.5 | `docs/adding-a-connector.md` | A new connector can be started from the guide |
| 9.6 | MCP-backed connector (design 7.1, plug-in point 4): reads a client system through its MCP server | Passes the same contract suite as the fixture, HubSpot, and Pipedrive connectors |

This phase can be pulled forward to follow Phase 3 if a real client appears early.

**Learning:** track 9.

## Phase 10 — Client deployment and hardening

| # | Task | Acceptance check |
|---|---|---|
| 10.1 | Client configuration file format and validation | Bad config fails before deploy |
| 10.2 | Onboarding runbook and client data-handling note | Owner completes a dry run in a second AWS account in under a day |
| 10.3 | Release workflow: tagged release applied to each client account through OIDC | Two test accounts updated from one tag |
| 10.4 | `cdk destroy` test in a scratch account | Nothing left behind |
| 10.5 | Security review against design section 17; IAM policies checked with cdk-nag | No high findings open |
| 10.6 | VM backfill runbook | Tested once in the learning lab |
| 10.7 | Portfolio write-up and a 3-minute demo script | Owner can give the demo without notes |

**Learning:** track 10.

---

## Deferred, with the door left open

Meeting prep briefs · QuickBooks connector · Teams and Google Chat adapters · webhooks for real-time sync · approvals through MCP · multi-tenant control plane · AgentCore Runtime · Slack Marketplace listing.
