# Scope — Design

**Status:** Draft for owner approval · **Date:** 2026-12-02 · **Owner:** saltylvn

Every external fact in this document was checked on 2026-12-02 unless it is marked **(verify)**. Sources are listed in section 20. Pricing and API rules change; the builder re-checks anything marked (verify) before relying on it.

---

## 1. Intent

Scope is a web app and a set of AI agents that give a small service or professional-services business an elevated view of how it is doing, and that take slow, repetitive work off the owner and team leads.

It reads the company's CRM, turns that into a small set of trustworthy numbers, and puts agents on top that explain the numbers, recommend changes to revenue and go-to-market approach, and carry out routine follow-up with a human approving each action. The team meets Scope where it already works: in Slack.

**Why it exists (owner's words, condensed):**

- Be an enabling tool that brings small and mid-size companies into the agentic age without needing an engineering team.
- Save owners and leaders real time, and prove it.
- Showcase the owner's React and AWS solutions-architect skills to hiring teams.
- Be something the owner can deploy for consulting clients.

**Who uses it:**

| Person | What they want from Scope |
|---|---|
| Owner / managing partner | One honest view of pipeline, pace against goal, and client risk; a weekly summary; fewer status meetings |
| Sales or account lead | Know which deals and clients need attention today; have follow-ups drafted |
| Team member | Ask a question in Slack and get a number they can trust |
| The owner of this project, as consultant | Deploy a copy for a client in under a day and show time saved |
| Hiring manager or prospect | Click a public demo, understand it in two minutes, look at the architecture |

## 2. Goals, non-goals, anti-goals

**Goals for version 1**

1. Connect HubSpot, then Pipedrive, through one adapter interface so other CRMs can be added without touching the rest of the system.
2. Four insights: weekly business review, forecast and goal pacing, speed-to-lead, client health and renewal risk.
3. Three agent capabilities: pipeline hygiene agent, ask-your-data, approval queue.
4. Three on-ramp features: AI readiness check, agent library, hours-saved tracker.
5. One Slack app with several bot personas that post, answer, and chime in when useful.
6. An MCP server so a client's own AI tools can use Scope's metrics and recommendations.
7. A public demo with three seeded companies that costs close to nothing to run and cannot produce a surprise bill.
8. One infrastructure template that deploys a complete copy per client into that client's own AWS account.
9. The core runs inside AWS always-free allowances. The only expected spend is model tokens and a few cents of S3.

**Non-goals for version 1**

- A Slack replacement. Scope has no channels or DMs of its own; discussion happens in Slack threads and is mirrored on the insight it belongs to.
- Multi-tenant SaaS. One deployment serves one company. Keys still carry an `org_id` so that door stays open.
- Meeting prep briefs, QuickBooks, Microsoft Teams, mobile apps. Designed for, not built.
- Machine-learning forecasting. Forecasts are transparent arithmetic the owner can check.
- Virtual machines in the product path (see section 15).

**Anti-goals — Scope has failed if any of these are true, even if it works**

- An agent changes a CRM record or sends a message to a customer without a human approving it.
- A number in the app cannot be traced to the records behind it.
- A bot interrupts a channel often enough that the team mutes it.
- A client or the demo generates an AWS bill nobody expected.
- The demo needs a sign-up, a sales call, or an explanation to make sense.
- The owner cannot explain every AWS service in the diagram in an interview.

## 3. Constraints

### 3.1 AWS free tier, as it works now

- Accounts created after 15 July 2025 choose a Free plan or a Paid plan. Both get up to $200 in credits. A Free-plan account is closed after 6 months or when credits run out, whichever is first. **Scope accounts use the Paid plan with budget alarms**, so they are never closed and always-free allowances keep applying.
- *Checked 2026-12-02 (AWS Free Tier FAQs):* a Free-plan account is suspended when it expires (6 months or credits gone); data is kept 90 days, then erased unless upgraded. On the Paid plan, remaining credits apply to bills until they expire 12 months after account creation, and always-free allowances continue "as long as you are an AWS customer"; usage above them is charged at standard rates. The Paid plan offers a per-project **monthly spend limit, minimum $20**, with alerts at 50/75/90% and an automatic pause of the project's resources when reached. Scope uses it as a last-resort backstop above the owner's $25-per-year budget (section 18). (Console details: verify when setting it up.)
- *Checked 2026-12-02 (CloudFront developer guide, flat-rate pricing plans):* accounts "using AWS Free Tier" (Free plan) are not eligible for flat-rate plans; a Paid-plan account is. Up to 3 Free flat-rate plans per account. Confirms the Paid-plan choice.
- Always-free allowances Scope relies on:

| Service | Always-free allowance per month | Scope's use |
|---|---|---|
| Lambda | 1M requests, 400,000 GB-seconds | All compute |
| DynamoDB | 25 GB, 25 read + 25 write capacity units, **provisioned mode only**, per Region per payer account | Operational data |
| Step Functions (Standard) | 4,000 state transitions | Nightly pipeline, weekly review |
| EventBridge Scheduler | 14M invocations | All schedules |
| SQS | 1M requests | Slack events, agent jobs |
| SNS | 1M publishes, 1,000 emails | Alarms and budget alerts |
| Cognito (Essentials or Lite) | 10,000 monthly active users, per account or per AWS Organization | Sign-in |
| CloudFront (pay-as-you-go) | 1 TB out, 10M requests | Web app and API front door |
| CloudFront flat-rate Free plan | $0, 1M requests and 100 GB, no overage charges; not available to Free-plan accounts | Public demo |

- **Not free:** Bedrock model calls (per token), Bedrock AgentCore (consumption-based, Paid plan only), S3 storage (cents at Scope's size) **(verify current S3 allowance)**, AWS WAF outside the CloudFront flat-rate plan, NAT gateways, Secrets Manager, customer-managed KMS keys, API Gateway beyond its trial **(verify)**.
- **Allowances are per payer account.** If client accounts were placed inside the owner's AWS Organization they would share one allowance. Each client deployment therefore lives in an account the client owns and pays for.
- On-demand DynamoDB tables get no free capacity. Scope uses one provisioned table.

### 3.2 Integration rules

- **HubSpot:** Service Keys are the current credential for single-account integrations and replace legacy private apps, which can reportedly no longer be created **(verify)**. APIs use date-based versions (`2026-03` seen; newer may exist **(verify)**). HubSpot hosts its own MCP server at `mcp.hubspot.com` for raw CRM access.
- **Slack:** the Free plan allows 10 apps. Slack's API terms name the Slack Marketplace as the only channel for commercially distributing apps, and the published summary suggests that handing customers a templated custom app is covered by that rule. Internal customer-built apps keep normal rate limits; commercially distributed non-Marketplace apps are limited to 1 request per minute and 15 messages on `conversations.history` and `conversations.replies`. See risk R1.
- **MCP:** the current specification is `2026-07-28`. It is stateless: no handshake, no session header, and Streamable HTTP is the transport. Dynamic Client Registration is deprecated in favour of Client ID Metadata Documents.
- **DuckDB-Wasm:** the host must send CORS headers, auth headers are not supported on remote reads, and HTTP range requests are unreliable on Firefox and with some pre-signed S3 URLs. *Checked 2026-12-02:* current builds do not bundle the Parquet or ICU extensions and download them from extensions.duckdb.org at run time, so the browser gets marts as Arrow IPC files with plain UTC timestamps, and extension downloads are switched off. The engine is about 36 MB (8 MB compressed); CloudFront compresses only files under 10 MB, so it is pre-compressed at upload.
- **Strands Agents on Lambda:** supported with an official Lambda layer for Python 3.10–3.13. The Lambda deployment guide does not provide streamed responses.

### 3.3 People and skills

One builder: an AWS solutions architect with strong SQL and Python and a revenue-leadership background. AI coding models do most of the implementation. The owner must be able to operate and explain everything, so each phase of the build plan carries an AWS learning track.

## 4. Approaches considered

### 4.1 How a client gets Scope — decided by owner

| Approach | Trade-off | Outcome |
|---|---|---|
| A. One hosted multi-tenant app | One thing to run; owner carries every client's AWS and AI cost and holds all client CRM data together; tenant isolation becomes the hardest problem | Rejected |
| **B. One copy per client from a single template, in the client's AWS account** | Client owns data and bill; each client gets their own always-free allowance; strong isolation; updates roll out copy by copy | **Chosen by owner** |
| C. Hybrid: shared control plane, per-client data plane | Best long-term shape; too much to build first | Deferred |

### 4.2 Compute — decided by owner

Lambda and always-free serverless services. Containers on Fargate and EC2 instances were rejected for the product path because neither has an always-free allowance and both add network cost.

### 4.3 Agent runtime — builder's call

| Approach | Trade-off | Outcome |
|---|---|---|
| **Strands Agents SDK on Lambda** | Open source, no platform fee, portable to AgentCore later; 15-minute Lambda limit; no streaming | **Chosen** |
| Bedrock AgentCore Runtime | Managed sessions, memory, identity; consumption-priced and Paid-plan only | Documented upgrade path; one learning lab |
| Hand-rolled loop on the model API | Fewest dependencies; reinvents tool calling, retries, tracing | Rejected |

### 4.4 Where analytics run — builder's call

| Approach | Trade-off | Outcome |
|---|---|---|
| **DuckDB in two places: Lambda for transforms and agent queries, DuckDB-Wasm in the browser for dashboards** | Dashboards slice data with zero backend calls; one SQL dialect everywhere; data marts must stay small | **Chosen** |
| DuckDB on Lambda only | Simpler; every chart interaction costs a Lambda call | Rejected |
| Athena | Managed; billed per data scanned; slower for small interactive queries | Rejected |

### 4.5 Team chat — decided by owner after pushback

A built-in Slack-style chat was dropped. Scope plugs into Slack through one app with several bot personas, behind a chat adapter so Teams or Google Chat can be added.

### 4.6 Front door — builder's call

CloudFront in front of S3 (web app) and Lambda function URLs (API). API Gateway was rejected because it has no always-free allowance **(verify)** and function URLs cost nothing beyond Lambda itself.

## 5. Architecture

```mermaid
flowchart LR
  subgraph Sources
    HS[HubSpot]
    PD[Pipedrive]
  end

  subgraph AWS["Client AWS account (one copy of Scope)"]
    SCH[EventBridge Scheduler]
    SF[Step Functions<br/>nightly pipeline]
    SYNC[Sync Lambdas<br/>one per connector]
    S3[(S3 data lake<br/>raw / curated / marts)]
    TX[Transform Lambda<br/>DuckDB]
    AG[Agent Lambdas<br/>Strands]
    BR[Bedrock models]
    DDB[(DynamoDB<br/>single table)]
    Q[SQS queues]
    API[API Lambda]
    MCP[MCP Lambda]
    SLK[Slack Lambda]
    COG[Cognito]
    CF[CloudFront]
    WEB[S3 web bucket<br/>React app]
  end

  USER[Browser<br/>React + DuckDB-Wasm]
  SLACK[Slack workspace]
  AI[Client's AI tools]

  SCH --> SF --> SYNC --> S3
  HS --> SYNC
  PD --> SYNC
  SF --> TX --> S3
  SF --> AG
  AG --> BR
  AG --> DDB
  AG --> Q
  USER --> CF --> WEB
  CF --> API
  USER --> COG
  API --> DDB
  API --> S3
  SLACK --> SLK --> Q --> AG
  AG --> SLACK
  AI --> MCP --> DDB
  MCP --> S3
```

**The flow in words:** on a schedule, sync functions pull changed records from each CRM into S3 as raw files. A DuckDB function reshapes them into one common model and then into small summary files called marts. Agents read the marts, write findings and proposed actions to DynamoDB, and post to Slack. The React app loads the marts straight into DuckDB running in the browser, so charts and filters respond instantly without calling the backend. Slack messages arrive at a small function that acknowledges them immediately and queues the real work. The MCP function exposes the same metrics and findings to outside AI tools.

**Region:** `us-east-2` by default; set per deployment. (It was `us-west-2` until 2026-12-03; see §23.) The builder confirms the chosen models are available there.

**Languages:** Python 3.13 for all Lambda code (matches the owner's skills, Strands, and DuckDB). TypeScript for the React app and for the CDK infrastructure code. Both are builder's calls.

## 6. Data

### 6.1 The common model

Every connector maps its CRM onto the same tables. Nothing downstream knows which CRM the data came from.

| Table | What it holds | Key fields |
|---|---|---|
| `companies` | Client or prospect organisations | id, name, owner_id, lifecycle, created_at |
| `contacts` | People | id, company_id, email_hash, created_at, source |
| `deals` | Opportunities and renewals | id, company_id, owner_id, pipeline, stage, amount, close_date, created_at, closed_at, is_won, deal_type |
| `deal_stage_history` | Each stage change | deal_id, stage, entered_at, exited_at |
| `activities` | Calls, emails, meetings, notes, tasks (metadata only by default) | id, type, direction, owner_id, contact_id, company_id, deal_id, occurred_at |
| `owners` | CRM users | id, name, email, team |
| `goals` | Targets the owner enters in Scope | period, metric, target, owner_id |

Every row also carries `org_id`, `source_system`, `source_id`, and `synced_at`.

### 6.2 The lake

```
s3://scope-<org>-data/
  raw/<source>/<object>/dt=YYYY-MM-DD/*.json.gz    as pulled, kept 90 days
  curated/<table>.parquet                           common model
  marts/<mart>.parquet                              small summaries the app loads
```

Transforms are plain SQL files in the repository, run by DuckDB in order. Each mart stays under 5 MB so the browser can fetch it whole.

**As built (Phase 3, 2026-12-02):** each mart is written twice, as Parquet (the lake's copy) and as Arrow IPC (what the browser loads, see R7), and `app/` holds `snapshot.json`, `metrics.json` and `companies.json` for the app. Lambda functions copy what they need to `/tmp`, run DuckDB there, and copy results back, rather than reading S3 through DuckDB's `httpfs` extension: DuckDB downloads extensions at run time, and the data is small enough that a copy takes well under a second.

### 6.3 Metrics have one definition

A single `metrics.yaml` names every metric, its SQL, its grain, and a plain-English description. The dashboards, the agents, ask-your-data, and the MCP server all read from it. This is what keeps numbers consistent between a chart, a Slack answer, and an agent's write-up.

### 6.4 Operational store

One DynamoDB table, provisioned at fixed capacity inside the 25/25 allowance (table plus at most one secondary index), no auto scaling. As built: table 10/10 and one index 5/5, leaving 10/10 for a scratch deployment in the same account. The key design is in `services/common/scope_common/store.py` and [docs/architecture/operational-table.md](../../architecture/operational-table.md); the keys and capacity live in one file (`table_schema.json`) read by both the CDK stack and the Python store. It holds: org settings, users and roles, agent configurations, insight cards, proposed actions and their approvals, the audit log, hours-saved events, sync cursors, Slack thread context (expires automatically), and the monthly model-spend counter.

### 6.5 Sync

- **Version 1 (Phase 3, as built):** each run takes a full snapshot of every object into today's `dt=` partition, paged and resumable from the keyset cursor saved after each page. The mapping reads each object's newest partition, so a snapshot is self-contained. Incremental pulls (below) arrive with the live CRMs in Phase 9, when record counts make full snapshots slow; they start from the same cursor.
- First run: full backfill, paged, resumable from a cursor.
- After that: incremental pull on a schedule (default hourly in business hours, plus the nightly pipeline), using each CRM's "modified since" filter.
- Webhooks are a later improvement, not version 1.
- The connector respects each CRM's rate limits and backs off on HTTP 429.

## 7. Connectors

One interface, implemented per CRM:

```
class CrmConnector:
    def check_access() -> AccessReport          # which scopes and objects are available
    def pull(object, since_cursor) -> Page       # read path, used by sync
    def propose_write(action) -> Preview         # what would change, shown to the approver
    def execute_write(approved_action) -> Result # only ever called with an approved action
```

- **HubSpot (first):** authenticates with a Service Key holding read scopes for companies, contacts, deals, owners, and activities, plus write scopes for tasks, notes, and deal updates. The key is stored in Systems Manager Parameter Store as an encrypted parameter.
- **Pipedrive (second):** API token, same storage. Its job in version 1 is to prove the interface holds for a second CRM.
- **Fixture connector:** reads seeded files instead of an API. The demo and all automated tests use it.

**How it is built (Phase 1, task 1.3) and the future problems each choice heads off:**

| Choice | Why, looking ahead |
|---|---|
| One shared **contract test suite** every connector must pass (`services/connectors/tests/contract.py`) | HubSpot and Pipedrive (Phase 9) and any later CRM are proven against the same rules as the fixture, so swapping CRMs cannot quietly change behaviour |
| **Keyset cursors** (last record's modified-time and id), opaque to callers | The same cursor resumes an interrupted backfill and starts the next incremental sync, so sync needs one code path, not two. Ids are not offsets, so records added mid-sync are not skipped |
| `ApprovedAction` carries a **fingerprint** of the exact action approved | An action edited after approval is refused. Phase 5's "edit" button must create a new proposal that is approved again, which keeps the audit log honest |
| **Replay refused:** each approved action executes once | A retried queue message or double click cannot write twice to a client's CRM |
| Approvals must name a person and a past, timezone-aware time | Every write in the audit log has a who and a when |

### 7.1 Extensibility: plug-in points

Scope is not one size fits all. Clients run different CRMs, accounting tools, ticketing systems, and AI tools. Four plug-in points let a deployment fit the client's systems without forking the code:

| # | Plug-in point | What plugs in | Where it is built |
|---|---|---|---|
| 1 | **Connector registry** | Each connector declares a `kind` (crm, accounting, ticketing, …) and its capabilities (read objects, write action types). The client configuration picks which connectors run. | Phase 3 (task 3.10) |
| 2 | **Tool registry for agents** | Agent definitions name tools; the registry resolves them. A new tool is a new entry, not a change to the runner. | Phase 5 (task 5.4) |
| 3 | **Scope as an MCP client** | An allowlisted outside MCP server's tools become agent tools. Read-only by default; any write tool is wrapped so it produces a proposed action, never a write. Text from the server is data, never instructions. Strands' MCP client support **(verify)**. | Phase 5 (task 5.12), used by the Analyst in Phase 6 |
| 4 | **MCP-backed connector** | A connector that reads a client system through its MCP server instead of a direct API. It must pass the same contract suite as every other connector. | Phase 9 (task 9.6) |

**Fixed whatever plugs in:**

- No write to a client system without a named person's approval (section 9.3).
- No new AWS service because a plug-in wants one (section 3.1); a plug-in that needs one is out of scope until the owner approves it.
- Outside MCP servers are untrusted: allowlisted per client, called with the least access they offer, and their output is never treated as instructions (risk R11).

## 8. Insights

All four are explainable arithmetic over the common model. Each produces an *insight card*: a headline, the number, the trend, the records behind it, and a suggested next step.

| Insight | How it is computed | Shown as |
|---|---|---|
| **Weekly business review** | Compares this week to last week and to the 8-week average across pipeline created, deals won and lost, pace, speed-to-lead, and client health changes. The write-up agent turns the top changes into a short narrative. | Monday digest in Slack and a page in the app |
| **Forecast and goal pacing** | Open deal amounts weighted by the company's own historical stage-to-win rates, plus revenue already won, against the goal for the period. Shows the gap and what closes it. | Pace gauge, gap table |
| **Speed-to-lead** | Time from a new contact or deal to the first outbound activity; share answered inside the target (default 1 business hour); list of leads still waiting. | Median, percent in target, waiting list |
| **Client health and renewal risk** | A green/yellow/red score from days since last two-way activity, activity trend, open deal or renewal date proximity, and owner changes. Every score lists its reasons. | Client list sorted by risk |

**As built in Phase 4 (2026-12-03).** Cards are written by the pipeline (`scope_pipeline/insights.py`) to the operational table and to `insights.json`, and Overview shows them; every number on a card is a metric value or a record from `metrics.yaml`. Speed-to-lead counts business minutes in the org's time zone and working hours (org settings, default Monday–Friday 9:00–17:00, target 60 minutes). The weekly review covers pipeline created, revenue and deals won, deals lost, new leads, typical first reply, leads answered in target, and clients that went quiet; pace is a quarter-to-date figure with no weekly history, so it is on its own card instead. Client health does not yet use owner changes: the common model keeps only the current owner, and owner history arrives with incremental sync in Phase 9.

## 9. Agents

### 9.1 Shape

Each agent is a definition in the **agent library**, not custom code:

```
id, name, persona, purpose
trigger: schedule | event | mention
tools: [list of allowed tools]
autonomy: suggest | act_with_approval | act_automatically
settings: plain-language options the client can change
minutes_saved_per_action: default estimate, editable
model_tier: small | main
```

One shared runner loads a definition and executes it with Strands. Switching an agent on, changing its schedule, or tightening its autonomy is a settings change in the app.

### 9.2 Version 1 library

| Agent | Persona in Slack | Trigger | What it does |
|---|---|---|---|
| Pipeline hygiene | "Scope Pipeline" | Nightly | Finds stale deals, deals with no next step, and past-due close dates; drafts the follow-up task or message; sends each as a proposed action |
| Analyst (ask-your-data) | "Scope Analyst" | Mention in Slack, or the Ask box in the app | Answers questions from the marts and shows the number, the period, and the query |
| Briefing | "Scope Briefing" | Monday morning, org's time zone | Writes the weekly business review |
| Lead watch | "Scope Pipeline" | Hourly in business hours | Flags leads past the response target to their owner |
| Client watch | "Scope Briefing" | Nightly | Flags clients that turned yellow or red |

### 9.3 The approval queue

Anything that changes an outside system is a **proposed action**: what will change, why, and a preview. A person approves or rejects it with one button in Slack or in the app. Only approved actions reach `execute_write`. Every proposal, decision, and result is written to the audit log with who and when.

Autonomy defaults to `act_with_approval`. `act_automatically` exists only for low-risk internal actions (for example, creating a reminder task for the deal owner) and is off until the client turns it on per agent.

### 9.4 Ask-your-data safety

The model writes SQL against a short list of approved views only. The SQL is parsed and rejected unless it is a single read-only `SELECT`; it runs on a read-only DuckDB connection with a row limit and a timeout. The answer always shows the figure, the time period, and a "how this was calculated" link.

*As built (Phase 6):* rules first, model on top. Reviewed questions (`data/ask/questions.yaml`) are matched by keywords and answered by reviewed SQL with no model call; only other questions reach the Analyst, and only when models are on and the daily ask cap has room. The guard parses with DuckDB's `json_serialize_sql` and walks the tree: one SELECT, approved views only, no schema names, no table functions, allowlisted functions only (no clock, no files, no settings). Queries run in a sealed in-memory DuckDB (`enable_external_access=false`, configuration locked). The Analyst's figure must be a cell of a query it actually ran. The guard is server-only: DuckDB-Wasm has no JSON extension, so the browser runs only the reviewed rule SQL that ships with the app.

### 9.5 Models and spend

- Two tiers set in configuration, never hard-coded: `small` for routing, classification, and short replies; `main` for reasoning and write-ups. The builder picks current Bedrock models at build time from the pricing page.
- Each deployment has a monthly token budget. In the owner's account it must fit inside the $25-per-year cap (section 18) together with everything else; start at $1 per month and raise only with the owner's approval. A counter in DynamoDB is checked before every model call. At 80% the owner is alerted; at 100% agents fall back to rule-based output without narrative until the month resets or the budget is raised.
- Strands is model-agnostic, so a deployment can point at another provider through configuration.

**Six layers that keep model spend inside the owner's budget (owner approved, 2026-12-02):**

1. **Cheap models only, enforced by IAM.** Agent roles may call `bedrock:InvokeModel` only on an explicit list of low-cost model ARNs (today: Nova Micro, Nova Lite, Nova 2 Lite). A configuration mistake cannot reach an expensive model.
2. **Spend counter with reservation.** Before each call the runner reserves the call's worst-case cost (input tokens plus `max_tokens` at list price) against the monthly counter in DynamoDB, then settles to actual usage. A call that would cross the budget is not made; the agent falls back to rule-based output.
3. **Hard limits per call and run.** `max_tokens` on every call, a maximum number of tool-loop steps per agent run, and reserved concurrency on agent functions.
4. **Pre-generated demo.** Demo agent output is generated on a schedule, in batch mode where available, and served as static files. Live demo ask-your-data has a global daily cap; after it, visitors see worked examples.
5. **AWS-level stop.** An AWS Budget filtered to Bedrock with a budget action that attaches a deny-`bedrock:InvokeModel` policy to the agent roles when exceeded. Budget-action pricing **(verify)**.
6. **No AWS spend in development.** Unit and integration tests use recorded model replies. Local development may use a free local model through Strands' Ollama provider. Only the 5.1 smoke test calls Bedrock.

**Prices checked 2026-12-02** (aws.amazon.com/nova/pricing, US East, standard on-demand, per 1M tokens input / output): Nova Micro $0.035 / $0.14 · Nova Lite $0.06 / $0.24 · Nova 2 Lite $0.33 / $2.75 (geo cross-Region) · batch about half. `us-east-2` availability and prices **(verify)**. Estimated demo use for three companies: about $11 per year (weekly reviews ~$1, nightly hygiene ~$6, capped live questions ≤ $4).

**As built in Phase 5 (2026-12-03), models off.** Code in `services/agents/scope_agents`, definitions in `services/agents/definitions/`. `mode: agent | rules` was added to the definition shape: lead watch and client watch are rules-only (their output is a list of records, so a model adds cost and nothing else). Every model run is followed by a check in code (`library.py`): hygiene fills any deal the model missed with a rule proposal; the briefing's numbers must all be written in the review. `suggest` agents cannot list `propose_action`; `act_automatically` is refused for any kind outside the low-risk set (`create_task`, `notify_owner`). A deployment runs with `MODEL_PROVIDER=none` until its config sets `agents.modelProvider: "bedrock"`, which also adds the IAM allowlist and the Bedrock-only budget. Layer 5's deny action was added the same day, after the owner approved `AWS::Budgets::BudgetsAction`: at 100% of the monthly Bedrock budget, AWS Budgets attaches a deny-InvokeModel managed policy to the agents' role, through a role that may attach or detach only that policy on only that role. AWS does not undo it; the owner reverses the action in the Budgets console after the month resets. The 5.1 smoke test ran the same day: Nova writes `<thinking>` blocks, which the runner strips, and the small tier's output limit was raised from 400 to 1,000 tokens. The MCP client (plug-in point 3, task 5.12) is `outside_tools.py`: the deployment's allowlist of exact hosts ships empty, a client names the read and write tools it wants from each server, write tools only create proposals, and read output is wrapped as untrusted data. Strands' `MCPClient` does the protocol work (`mcp` 2.3.0 under it).

## 10. Slack

**One app, several personas.** A single Slack app posts under different display names and icons per agent. This stays inside the Free plan's 10-app limit.

**Message flow.** Slack requires an answer within 3 seconds. The Slack function checks the request signature, puts the event on an SQS queue, and returns immediately. A worker picks it up, runs the right agent, and posts the reply in the thread.

**What the bots do**

1. **Post on schedule:** the Monday review, nightly findings, lead alerts, each to a configured channel.
2. **Answer when mentioned:** `@Scope what's our pipeline for January?`
3. **Collect approvals:** proposed actions arrive with Approve and Reject buttons.
4. **Chime in when useful:** in channels where the app has been invited and chime-in is switched on.

**Chime-in policy.** This is the feature most likely to annoy people, so it is conservative by design:

- Off by default; enabled per channel.
- Stage 1 is free and rule-based: does the message mention a known client, deal, or metric keyword, and does Scope hold a relevant open insight?
- Stage 2 runs only if stage 1 passes: the `small` model decides whether a reply would help and how confident it is.
- Replies go in the thread, never the main channel. At most one unprompted reply per thread and a configurable daily cap per channel.
- A "not helpful" reaction mutes that topic in that channel for a week and is logged for tuning.

**Data handling.** Scope does not call `conversations.history` or `conversations.replies`. It works only from events Slack pushes to it and keeps a short thread context in DynamoDB that expires after 24 hours. Message text is sent to the model only for stage 2 and for direct mentions.

**Adapter.** All of the above sits behind a `ChatAdapter` interface (`post`, `reply`, `ask_approval`, `on_message`) so Teams or Google Chat can be added.

**As built in Phase 7 (2026-12-04), not installed or deployed.** Code in `services/slack/scope_slack`, manifest in `services/slack/manifest.yaml`, steps in `docs/runbooks/slack.md`. The adapter added `update` (to replace an approval's buttons with the decision) and `tell` (an ephemeral message, used to refuse an approval from someone who is not a lead or owner). The Slack client is a small `urllib` wrapper that allows only `chat.postMessage`, `chat.postEphemeral` and `chat.update`; a test greps the whole repository for the two history methods. The receiver checks `v0=` HMAC-SHA256 of `v0:timestamp:body` with a constant-time compare and a 5-minute window, answers Slack's URL check, and queues everything else; the worker drops events it has already seen (by event id) and events from other workspaces. Personas use `chat:write.customize` (checked 2026-12-04). Mentions go to the same Analyst as the Ask screen: reviewed questions with no model, then the model only when models are on and the ask cap has room. Approvals run through the same approval queue as the app, so a decision in either place shows in both. Chime-in's stage 2 is the `chime_in` agent (small tier, one step), and its reply must pass a code check: at most 60 words, and every number in it must appear in the insight it is about. The manifest asks for `channels:history` and `groups:history` only because Slack sends `message` events to apps that hold them; Scope never calls a history method. The public demo shows a day of `#sales` for each company, recorded from the real worker with a fake transport (7.8).

## 11. MCP server

- A Lambda function behind its own URL, speaking Streamable HTTP per the `2026-07-28` specification. Stateless by design, so Lambda fits without session storage.
- It does **not** re-expose raw CRM records; HubSpot's own MCP server does that. It exposes what only Scope has.

| Tool | Returns |
|---|---|
| `get_business_snapshot` | The headline numbers for a period |
| `get_metric` | Any metric in `metrics.yaml`, with optional breakdown |
| `list_insights` | Current insight cards with their reasons |
| `get_pipeline_risks` | Deals flagged by the hygiene agent |
| `get_client_health` | Clients by risk with reasons |
| `ask_data` | A natural-language question answered through the ask-your-data path |
| `list_pending_approvals` | Proposed actions awaiting a decision |
| `get_hours_saved` | The tracker's totals and assumptions |
| `get_readiness_report` | The latest AI readiness check |

- Version 1 is read-only. Approving actions through MCP is deferred.
- **Auth:** client deployments require a bearer token issued by Cognito and validated in the function. The public demo runs a separate, unauthenticated, read-only endpoint over seeded data. See risk R4.

## 12. Web app

**Stack (builder's calls):** React with TypeScript, Vite, React Router, TanStack Query for server state, DuckDB-Wasm for in-browser analytics, a charting library chosen at build time, Tailwind for styling. Static build served from S3 through CloudFront.

**How data reaches the browser.** One `DataSource` abstraction with two implementations:

- *Demo:* fetches public mart files from CloudFront.
- *Client:* asks the API for short-lived pre-signed links, downloads each mart whole, and registers it with DuckDB-Wasm from memory. Downloading whole files avoids the range-request and auth-header limits in section 3.2.

After that, every filter, breakdown, and drill-down is a local SQL query.

**Screens**

| Screen | Purpose |
|---|---|
| Overview | Pace against goal, the four insight headlines, hours saved this month |
| Pipeline | Stages, stale deals, forecast and gap |
| Leads | Speed-to-lead, who is waiting |
| Clients | Health list with reasons, upcoming renewals |
| Weekly review | The current and past reviews |
| Ask | Ask-your-data with the calculation shown |
| Approvals | Proposed actions: approve, reject, edit |
| Agents | The agent library: switch on, settings, autonomy, run history |
| Readiness | The AI readiness check and recommended next agents |
| Settings | Connections, goals, Slack channels, model budget, users |

**Sign-in:** Cognito hosted sign-in. Roles: owner, lead, member. The API verifies the token and role on every request.

## 13. On-ramp features

**AI readiness check.** Runs when a CRM is first connected and monthly afterwards. Rule-based checks in SQL score five areas from 0 to 100: record completeness, pipeline hygiene, activity logging, duplicate rate, and data freshness. The result is a short report: the score, what is holding it down, the three fixes that matter most, and which agents are safe to switch on now. This is the first thing a new client sees, and it is the natural opening of a sales conversation.

**Agent library.** Section 9. Presented as a catalogue: what each agent does, what it needs, what it is allowed to touch, and an estimate of time saved.

**Hours-saved tracker.** Each completed agent action records its type. Each type has an editable minutes-saved estimate. The tracker shows totals by week and by agent, and always shows the assumptions beside the total so the figure is defensible in front of a client.

## 14. Public demo

- **Three seeded companies, switchable from a menu:** a marketing agency and an IT managed-services firm shaped like HubSpot data, and a home-services company shaped like Pipedrive data, which shows the plug-in design working across CRMs.
- Data comes from a deterministic generator. Dates are stored relative to "today" so the demo never looks stale.
- No sign-up. A banner says it is a demo on generated data.
- **Cost design:** the demo is a static site plus static mart files, queried entirely in the visitor's browser. Agent outputs (reviews, findings, readiness reports) are generated ahead of time by a scheduled job with a fixed cost. Live ask-your-data is limited by a global daily cap; when the cap is reached, visitors see worked examples instead.
- The distribution uses the CloudFront flat-rate Free plan so a traffic spike cannot create charges.
- Slack is shown inside the app as a rendered thread view of real bot output, because visitors cannot join a private workspace. Live Slack demos use the owner's own workspace.
- A public read-only MCP endpoint over the seeded data lets a hiring manager add Scope to their own AI tool in one step.
- An "Architecture" page in the demo shows the diagram, the free-tier budget, and links to the repository.

## 15. Virtual machines

Nothing in the product path runs on a VM, because EC2 has no always-free allowance under the current programme and a VM in a private network usually brings NAT cost.

Where a VM is the right tool, and how the project uses that for learning:

| Case | Why a VM fits | In this project |
|---|---|---|
| A first-time backfill too large for Lambda's 15-minute limit | Long single job with lots of memory | Documented runbook: a short-lived EC2 Spot instance running the same transform code, terminated after |
| Learning lab | VPCs, security groups, instance roles, Session Manager | One credit-funded lab in the mentorship track: run the DuckDB transform on a small instance with no public IP and no NAT, then tear it down |

## 16. Per-client deployment

- One CDK application. Each client is one configuration file: name, Region, time zone, connectors, Slack on or off, model budget, alert email.
- `cdk deploy` with a client's configuration creates the whole stack in the client's own AWS account.
- CRM and Slack credentials are entered once into Parameter Store by a setup script; they never live in the repository.
- **Onboarding runbook (target: under one working day):** client creates a Paid-plan AWS account and a budget → grants a deployment role → deploy → enter CRM key → first sync → readiness check → install the Slack app → switch on the first agents.
- **Updates:** tagged releases. A GitHub Actions workflow assumes a deployment role in each client account through OIDC and applies the release. No long-lived AWS keys anywhere.
- The demo is deployed by the same template with the fixture connector.

## 17. Security and privacy

- Least-privilege IAM role per Lambda function. No wildcard resource permissions.
- All data encrypted at rest with AWS-managed keys and in transit with TLS.
- S3 buckets block public access; only the demo's mart prefix is readable, and only through CloudFront.
- Secrets in Parameter Store as encrypted parameters. Nothing secret in code, logs, or the repository.
- Every public endpoint authenticates in its own way: the API by Cognito token, Slack by request signature, MCP by bearer token.
- Each Lambda function has a reserved-concurrency ceiling. That is the cost blast shield if an endpoint is hammered.
- **Data minimisation toward the model:** prompts carry aggregates and the specific records needed, not whole tables. Contact emails are hashed in the lake. Activity bodies are not synced unless the client opts in.
- The audit log records every agent run, model call (size and cost, not content), proposed action, and decision.
- The builder confirms the model provider's data-use terms before any client data is sent **(verify)**.

## 18. Cost guardrails

**Estimated monthly use for one small client (builder's estimate, to be measured):**

| Resource | Estimate | Allowance | Share |
|---|---|---|---|
| Lambda compute | ~51,000 GB-seconds | 400,000 | ~13% |
| Lambda requests | ~100,000 | 1,000,000 | ~10% |
| Step Functions transitions | ~400 | 4,000 | ~10% |
| DynamoDB storage | < 1 GB | 25 GB | < 4% |
| SQS requests | ~60,000 | 1,000,000 | ~6% |
| Cognito users | < 50 | 10,000 | < 1% |

**Guardrails that ship in the template**

1. AWS Budgets with email alerts. **Owner's account (demo and test deployments):** Scope must be self-sustaining: steady-state use stays inside always-free allowances. The owner's AWS credits (about $100, expiring 12 months after account creation) may be spent; out-of-pocket cash is capped at $25 per year (owner, 2026-12-02). Budgets: (a) an annual **net** cost budget of $25 (after credits) with alerts at 50%, 80%, 100% actual and 100% forecast; (b) an annual **gross** usage budget (before credits) equal to credits plus $25 for year 1, then $25, so credits are not burned by accident; (c) a monthly gross budget of $10 with alerts at $5 and $10 to catch a runaway early. Whether Free Tier credits apply to Bedrock tokens **(verify)**; if not, model tokens count as cash from day one. **Client accounts:** alerts at $1, $5, and the client's chosen ceiling. Budgets alert; they do not stop spending. The other guardrails below are what keep spend low. In the owner's account, the Paid plan's monthly spend limit (minimum $20) is also set as a hard stop that pauses resources if something runs away.
2. The model token budget in section 9.5.

**Two cost stages (owner, 2026-12-02).**

| Stage | When | Spending approach |
|---|---|---|
| **Credits year** | From account creation until the credits expire (12 months) | Use the ~$100 of credits on purpose: building and testing, the mentorship labs (including the one-off EC2 lab and the AgentCore lab), and model-tier experiments. Cash still capped at $25. |
| **Free stage** | After the credits expire, indefinitely | Only always-free allowances and free tools. Model tokens are the only expected cash cost and must fit inside $25 per year together with S3; if they would not, agents fall back to rule-based output. No paid labs or experiments. |

The switch is planned, not discovered: STATUS records the credit expiry date, and one month before it the builder reviews every recurring cost against the free stage and lowers the model token budget to fit.
3. Reserved concurrency on every function.
4. Log retention set to 14 days on every log group.
5. No NAT gateways, no VPC for Lambda, no Secrets Manager, no customer-managed keys, no provisioned concurrency.
6. A tagged-resources check in CI that fails the build if the template adds a service not on the approved list.
7. A `cdk destroy` that removes everything, tested in CI against a scratch account.

## 19. Observability

Structured JSON logs through Powertools for AWS Lambda; a correlation id carried from Slack event or API call through the queue to the agent run; a small CloudWatch dashboard; alarms (within the free allowance **(verify)**) on function errors, queue age, dead-letter messages, and sync failures; a "System health" panel in Settings so a non-technical owner can see that sync and agents are running.

## 20. Risks and open questions

| # | Risk | Position |
|---|---|---|
| R1 | **Slack's terms restrict commercial distribution outside the Marketplace**, and may cover a templated app given to clients. | The demo and the owner's own workspace are unaffected. Before the first paying client: read the full API terms and ask Slack whether an app created inside a client's workspace by their consultant counts as internal; otherwise plan a Marketplace listing. The design avoids the rate-limited methods either way. Not legal advice. |
| R2 | Model calls are never free. | Two tiers, token budget, pre-generated demo output, rule-based fallback. |
| R3 | HubSpot credentials and scopes are in transition (Service Keys replacing private apps). | `check_access()` reports exactly what a key can reach; the builder verifies the current flow first. |
| R4 | MCP authorization is moving to Client ID Metadata Documents, which Cognito may not support. | Version 1 uses pre-registered clients and bearer tokens; the demo endpoint is unauthenticated and read-only. Revisit when the first client asks for it. |
| R5 | Always-free allowances are shared across an AWS Organization. | Each client uses their own standalone account. |
| R6 | Free-plan accounts are closed at 6 months. | Paid plan plus budgets from day one. |
| R7 | DuckDB-Wasm limits on remote reads; engine size; extensions fetched from a third-party host. | Whole-file download into memory; marts capped at 5 MB; Arrow IPC marts and no extensions; engine loaded lazily and pre-compressed; headline numbers from a snapshot. |
| R8 | Lambda limits: 15 minutes, no streamed agent replies. | Agent work is queued and replies are posted when done; large backfills use the VM runbook. |
| R9 | CRM data contains personal information. | Section 17. A client data-processing note is part of onboarding. |
| R10 | Scope is large for one builder. | The plan is phased so every phase ends in something demoable; the demo ships before the first live CRM connection. |
| R11 | **Outside MCP servers and plug-ins are untrusted.** A tool's output can carry instructions (prompt injection), and a write tool could bypass approvals. | Per-client allowlist; read-only by default; write tools wrapped into proposed actions; tool output passed to models as quoted data; contract and approval tests apply to every plug-in (section 7.1). |

## 21. Things to keep in mind throughout the build

1. **Demo first.** Every phase must leave the public demo working and better than before.
2. **The fixture connector is the test harness.** If a feature cannot run on seeded data, it is not finished.
3. **One definition per metric.** New numbers go into `metrics.yaml` or they do not ship.
4. **No silent writes.** Any new action type goes through the approval queue.
5. **Show the working.** Every figure links to its records; every agent message says why it is speaking.
6. **Stay on the approved service list.** A new AWS service needs a line in section 3.1 with its allowance and a reason.
7. **Cost is a feature.** Each pull request that adds a Lambda function or schedule updates the estimate in section 18.
8. **Plain language in the product.** Owners are not engineers. No jargon in the interface or in bot messages.
9. **Bots earn their place.** Default to quiet. Measure "not helpful" reactions.
10. **Explainable to an interviewer.** Each phase ends with the owner writing a short "what I built and why" note for the portfolio.
11. **Verify before trusting memory.** Pricing, API versions, and SDK usage are checked against current documentation at build time.
12. **Secrets never enter the repository or the logs.**

## 22. What is left to the builder

- Exact model choices per tier, and the charting library.
- DynamoDB key design within the single-table rule.
- The precise SQL for each mart and the thresholds for client health and readiness scoring, tuned on the seeded data.
- How DuckDB and its extensions are packaged for Lambda (layer or container image).
- Whether the API uses one function or a few; the test framework; CI layout.
- Visual design of the app, within "clear, calm, and readable by a business owner".

**Known gotchas to check early (each marked verify):**

- Slack personas need the `chat:write.customize` scope to post under per-agent names and icons.
- CloudFront origin access control in front of a Lambda function URL needs the caller to send a payload hash header on POST and PUT requests. The Slack and MCP endpoints therefore use their own function URLs and authenticate in code.
- Function URL permissions may require both `lambda:InvokeFunctionUrl` and `lambda:InvokeFunction`.
- DuckDB on Lambda needs its home directory pointed at `/tmp` and the `httpfs` extension packaged with the function rather than downloaded at run time.
- A function URL response is capped at about 6 MB, which is why marts are delivered by pre-signed link and not through the API.
- Step Functions Standard workflows count every retry as a transition; keep retries inside the Lambda where possible.

## 23. Decision log

**Decided by the owner:** per-client deployment in the client's AWS account · serverless on always-free services with Lambda · Slack integration with bots instead of built-in chat · React and DuckDB · an MCP server · HubSpot first · all four insights · pipeline hygiene, ask-your-data, approval queue · readiness check, agent library, hours-saved tracker · public demo with marketing agency, IT managed services, and home services companies · public repository, kept current as a showcase.

**2026-12-02, owner:** Scope must be self-sustaining on price and never need paid scaling. The owner's AWS credits (about $100) may be used; out-of-pocket cash is capped at $25 per year. A Paid-plan account with budget alerts is accepted (alerts do not stop spending). Changed: section 18 guardrail 1, section 9.5 token budget and six-layer model spend plan, build plan task 0.2, AGENTS.md rule 1. Later the same day the owner set two stages: use the credits in the first year, then free-cost tools only (section 18, "Two cost stages").

**2026-12-02, builder (task 1.3):** connector contract suite, keyset cursors, fingerprinted approvals with replay protection. See section 7.

**2026-12-02, owner:** Scope must be able to plug in MCP servers, other connectors, CRMs, and tools per client, so it can be offered to companies with different systems. Not one size fits all. Added section 7.1 (four plug-in points), risk R11, and build plan tasks 3.10, 5.12, and 9.6.

**2026-12-02, builder (Phase 3), open to change:**
- *Transform without `httpfs`:* functions copy lake files to `/tmp` and back instead of DuckDB reading S3 directly. The build plan said `httpfs`; DuckDB downloads that extension at run time (the same finding as R7), and the data is small. Build plan 3.3 updated.
- *Sync v1 takes full daily snapshots,* resumable by cursor; incremental pulls wait for Phase 9 (§6.5).
- *The API reads the person's token from an `X-Scope-Token` header,* because CloudFront's origin access control signs requests to the function URL with its own `Authorization` header (AWS docs, checked 2026-12-02). The function URL requires IAM, so only CloudFront can call it.
- *Cognito Essentials with the classic hosted sign-in page.* Managed login v2 needs a branding resource, a new resource type. Essentials and Lite both include 10,000 free monthly active users with no end date (AWS pricing page, 2026-12-02).
- *Roles are Cognito groups* (`owner`, `lead`, `member`), read from the access token's `cognito:groups` claim.
- *The app client id is kept in a Parameter Store value the API reads at start-up,* which breaks a dependency loop (API → client → app address → API).
- *Mart links are pre-signed S3 URLs valid 5 minutes;* the data bucket allows cross-origin GET from any origin, because the signed link is itself the credential.
- *Each deployment is one config file* (`infra/config/<name>.json`) whose connector list is validated by the registry in CI.
- *Functions run on arm64, Python 3.13,* with reserved concurrency summing to 9. AWS keeps 10 unreserved, so an account limited to 10 concurrent executions must request more first (free; runbook `docs/runbooks/backend.md`).
- *Structured logs are plain JSON lines for now;* Powertools (§19) joins with the agents in Phase 5, where correlation ids matter.

**2026-12-03, builder (Phase 4), open to change:**
- *Business minutes are computed in the pipeline,* with DuckDB's ICU time-zone functions. The browser's DuckDB has no ICU, so the leads mart carries the result. The time zone comes from the deployment config (`timeZone`) or the stored org settings.
- *Org settings are one validated model* (`scope_common/settings.py`): time zone and the lead response target and hours. A change applies at the next nightly run.
- *A saved goal moves pace and the gap at once.* The snapshot records the goals it was built with; when the saved goals differ, the browser replaces the `goals` table in DuckDB and reruns only the metrics whose SQL reads it. The demo keeps a visitor's goal in that browser; a client deployment saves it through `PUT /api/goals` (lead or owner). Settings writes need the owner.
- *Writes carry the body's SHA-256 in `x-amz-content-sha256`,* because CloudFront's origin access control needs it to sign a PUT or POST to a function URL (CloudFront developer guide, checked 2026-12-03). The API checks the hash again, accepts at most 4 KB, never echoes the input in an error, and audits every write.
- *CloudFront turns only 404 into the app,* not 403, so a member's 403 from the API reaches the app as a 403. S3 answers 404 for a missing path because origin access control may list the site bucket. An API with no data yet answers 503, not 404.
- *The weekly review is rule-based:* each measure against the week before and the 8-week average, in the org's local weeks. A change is "top" when it moves at least 25% against the average, with a floor so tiny averages do not exaggerate.
- *The readiness check scores 13 checks in SQL* (`marts/40_readiness.sql`): 100 points at 98% of records passing, 0 at 60%. The words and the agent gates are in `scope_pipeline/readiness.py`; an agent is "safe to switch on" when every area it relies on scores 70 or more.
- *The seed plants data-quality problems only on records older than 180 days,* so the readiness scores differ by company while every recent insight stays the same.

**2026-12-03, builder with the owner (account setup), open to change:**
- *The default Region is `us-east-2` (Ohio), not `us-west-2`.* The owner's account was made with "Sign up for AWS (new)", which places every Regional resource in the project's Region, chosen from the contact address (US → `us-east-2`). AWS Account Management guide, "AWS Regions for your projects", checked 2026-12-03. A client on a classic account can still pick any Region per deployment.
- *Advanced features stay off, so there is no IAM Identity Center.* Activating them removes the account's spend limit for good, which breaks guardrail 1. The owner runs one-time setup (the GitHub deploy role, `cdk bootstrap`) in AWS CloudShell, and GitHub Actions deploys with short-lived OIDC credentials; no AWS keys enter a build container.

**Builder's calls, open to change:** Pipedrive as second CRM · Strands Agents as the agent framework · DuckDB in both Lambda and the browser · Python for Lambda code, TypeScript for React and CDK · CloudFront with function URLs instead of API Gateway · Cognito for sign-in · Parameter Store for secrets · `us-east-2` · one Slack app with personas · read-only MCP in version 1 · the home-services demo company running on Pipedrive-shaped data · rule-based forecasting and health scores · Paid-plan AWS accounts with budgets.


**2026-12-04, builder (Phase 6), open to change:**
- *The SQL guard is server-only.* DuckDB-Wasm 1.33 does not bundle the JSON extension that provides `json_serialize_sql`, and extension downloads are off (R7), so the browser cannot parse SQL safely. The browser therefore runs no SQL a person or a model wrote: only the reviewed rule SQL bundled with the app, which CI passes through the server guard.
- *The public demo is rules-only for Ask,* in line with the Phase 5 owner decision: 23 reviewed questions answer in the browser at $0, and anything else gets the worked examples. The demo's ask cap is therefore 0 model calls a day (6.4). A client deployment sets its own cap (`AskCap`, one conditional DynamoDB write per question).
- *Wiring `/api/ask` to the Analyst in a client deployment is deferred* to the next deployment task: the Analyst, guard and cap are built and tested, but no route calls them yet.

**2026-12-04, builder (Phase 7), open to change:**
- *The receiver is a public function URL with no AWS auth.* Slack cannot sign AWS requests, so Slack's own signature is the check; a refused signature returns 401 before anything is queued, and bodies over 200 KB are refused.
- *The worker shares the agents' role,* so the Bedrock allowlist, the monthly budget and its deny stop cover Slack's model calls too.
- *The API's reserved concurrency drops from 5 to 3 when Slack is on,* so the receiver and worker (1 each) keep the total at 10 (open question 4). Alarms stay at 10.
- *No Slack SDK.* Three Web API methods over `urllib` are enough, and a new dependency needs the owner's approval; `slack_sdk` can replace it later behind the same adapter.
- *Slack secrets live in one SecureString* (`/scope/<orgId>/slack`, JSON with the signing secret and bot token), created by the owner in CloudShell.
- *Turning Slack off needs no deploy:* removing the `slack` block from the org's settings makes the worker ignore every event.

## 24. Sources (checked 2026-12-02)

- AWS Free Tier: https://aws.amazon.com/free/ · https://aws.amazon.com/free/faqs/ · https://builder.aws.com/content/3Kkt4kNiDSUnO3n6db2weSNubzE/the-dollar0-aws-account-in-2026-free-plan-credits-guardrails
- Lambda, Step Functions, SQS, SNS allowances: https://aws.amazon.com/free/serverless · https://aws.amazon.com/step-functions/pricing
- EventBridge Scheduler allowance: https://builder.aws.com/content/3KlUsGddUtlTJTEihmtO40vu6MG/free-aws-cron-jobs-eventbridge-scheduler-and-step-functions
- DynamoDB allowance: https://aws.amazon.com/dynamodb/pricing/
- Cognito allowance: https://aws.amazon.com/cognito/pricing
- CloudFront: https://aws.amazon.com/cloudfront/pricing/pay-as-you-go · https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/plans.html · https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda.html
- Bedrock and AgentCore pricing: https://aws.amazon.com/bedrock/pricing/ · https://aws.amazon.com/bedrock/agentcore/pricing/
- Strands Agents on Lambda: https://strandsagents.com/docs/user-guide/deploy/deploy_to_aws_lambda/
- HubSpot: https://developers.hubspot.com/docs/apps/developer-platform/build-apps/authentication/account-service-keys · https://developers.hubspot.com/changelog/service-keys · https://developers.hubspot.com/docs/build-with-ai/remote-mcp-server
- Slack: https://api.slack.com/pricing · https://docs.slack.dev/changelog/2025/05/29/rate-limit-changes-for-non-marketplace-apps/ · https://docs.slack.dev/apis/web-api/rate-limits
- MCP specification: https://modelcontextprotocol.io/specification/latest/changelog · https://blog.modelcontextprotocol.io/posts/2026-07-28/
- DuckDB-Wasm: https://duckdb.org/docs/current/clients/wasm/overview · https://duckdb.org/docs/current/clients/wasm/known_issues
