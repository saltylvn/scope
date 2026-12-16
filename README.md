# Scope

**An elevated view of your business, with AI agents that do the follow-up.**

[![CI](https://github.com/saltylvn/scope/actions/workflows/ci.yml/badge.svg)](https://github.com/saltylvn/scope/actions/workflows/ci.yml)
[![Live demo](https://img.shields.io/badge/demo-live-ff9900)](https://d2xvb8ftrwrxk8.cloudfront.net)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776ab)
![TypeScript](https://img.shields.io/badge/typescript-6.0-3178c6)
![AWS CDK](https://img.shields.io/badge/infra-AWS%20CDK-232f3e)

Scope is a web app and a set of AI agents for small service and professional-services companies. It connects to the CRM a business already uses, turns it into a handful of numbers an owner can trust, and puts agents on top that explain what changed, recommend what to do about it, and handle routine follow-up, with a person approving every action. The team talks to it in Slack.

It is built to bring small and mid-size businesses into the agentic age without an engineering team, and to run almost entirely on AWS always-free services.

> **Status: Phases 1–7 are built and tested, the public demo is live, and Phase 8 (the MCP server) is in progress.** Seeded data, 15 metrics, the demo web app, the backend, all four insights, the readiness check, four agents with an approval queue, ask-your-data and the Slack bot pass their tests in CI. Nothing is deployed to a client yet. See [docs/STATUS.md](docs/STATUS.md).

**Try it:** [live demo](https://d2xvb8ftrwrxk8.cloudfront.net) on made-up data · [2-minute walkthrough video](docs/demo/scope-demo-walkthrough.mp4) · [client demo kit](docs/demo/README.md)

<p>
  <img src="docs/images/demo-overview-mac.png" alt="Scope demo on a Mac: Overview with pace against the quarter's goal and insight cards with a next step" width="68%">
  <img src="docs/images/demo-overview-iphone.png" alt="Scope demo on an iPhone" width="26%">
</p>

## Why it matters

**The problem.** A small services firm (an agency, a consultancy, an accounting or design practice) usually has a CRM full of data and no analyst to read it. The owner finds out a quarter is behind when it is already lost, a new lead waits a day for a reply, and a quiet client is noticed only when they don't renew. Bigger companies solve this with a RevOps team and a BI stack; a small firm can't justify either.

**What Scope does about it.**

| For the business | How Scope delivers it |
|---|---|
| **Numbers the owner can trust** | 15 metrics, each defined once in [`data/metrics.yaml`](data/metrics.yaml) and checked against a hand calculation. Every number on screen opens the records behind it |
| **Problems caught early** | Pace against the quarter's goal with the deals that close the gap, speed-to-lead in business hours, and client health with the reasons, all as cards with a next step |
| **Time back, measured honestly** | Agents draft the follow-up and tidy the pipeline; the hours-saved tracker counts only work a person approved |
| **No loss of control** | Nothing changes a CRM or reaches a customer without a recorded human approval. Who decided, and when, is kept in an audit log |
| **No surprise bills** | Designed to run on AWS always-free allowances; AI is off until a deployment turns it on, with a monthly token budget and a hard stop. A cost guard in CI blocks expensive AWS services |
| **The client keeps their data** | Each client gets their own copy in their own AWS account, so the data and the bill never mix with anyone else's |
| **Safe adoption of AI** | An AI-readiness check scores the CRM's data quality and says which agents are safe to switch on |

## At a glance

| | |
|---|---|
| **694** automated tests | 574 Python (pytest) + 77 web (vitest) + 43 infrastructure (CDK), plus 8 browser journeys on 6 device profiles (Safari on iPhone, iPad and Mac; Chrome; Android; Firefox) |
| **15** metrics | One definition each; the SQL the browser runs is the same SQL the tests check |
| **4** agents | Pipeline hygiene, weekly briefing, lead watch and client watch, on one shared runner |
| **0** changes without approval | Enforced in the connector interface and tested in its contract suite |
| **$25 / year** | Hard cap on out-of-pocket spend for the demo, test deployments and model tokens together |
| **Phases 1–7** built | Each with acceptance checks, a phase review and a status hand-off |

## See it in two minutes

[![Watch the 2-minute walkthrough](docs/images/walkthrough-poster.png)](docs/demo/scope-demo-walkthrough.mp4)

A silent walkthrough with captions, made for a small business owner: the quarter at a glance, leads and clients that need attention, the weekly review, how the AI works, approving a drafted follow-up, and what the agents did today.

### How the AI works, in three pictures

The **How AI helps** screen draws these from each company's real agents and approvals, and saves each one as a 2400 × 1350 slide for client meetings.

| The agent loop | How Scope connects | Live feed |
|---|---|---|
| [![One agent's loop: wakes, reads, applies rules or AI, checks itself, drafts, you decide](docs/images/how-ai-helps-1-agent-loop.png)](docs/images/how-ai-helps-1-agent-loop.png) | [![How Scope connects: CRM and allowed tools, read-only connectors, agents, Amazon Bedrock, approvals and guardrails](docs/images/how-ai-helps-2-connects.png)](docs/images/how-ai-helps-2-connects.png) | [![Live feed: what the agents did today, what waits, time saved, AI cost](docs/images/how-ai-helps-3-live-feed.png)](docs/images/how-ai-helps-3-live-feed.png) |
| One loop on a schedule: read, think, check, draft, and wait for a person | Read-only connectors, AI inside the client's AWS account, guardrails, and approval before any change | Today's runs, what waits, time saved, and changes made without approval: zero |

## What's built

| | |
|---|---|
| **Data** | Three invented companies (two HubSpot-shaped, one Pipedrive-shaped) with planted problems; one common model; SQL transforms; 15 metrics, each defined once and checked against a hand calculation |
| **Insights** | Forecast and goal pacing with the deals that close the gap · speed-to-lead in business hours · client health with reasons · a weekly review against the 8-week average · insight cards with a next step · goals you set in Settings |
| **AI readiness** | Five data-quality areas scored 0–100 in SQL, the three fixes that matter most, and which agents are safe to switch on |
| **Agents** | Pipeline hygiene, weekly briefing, lead watch and client watch on a shared Strands runner. AI only where it helps, with every output checked in code against the data and rules filling any gap. Amazon Bedrock Nova models from an approved list, a monthly token budget and a hard stop. Outside MCP tools only from an allowlist, where writes become proposals |
| **Approvals and hours saved** | Every proposed change waits with its reason until a lead or the owner approves it; who decided, and when, is recorded. Time saved counts only approved work |
| **Demo app** | Overview, Pipeline, Leads, Clients, Weekly review, Readiness, Approvals, Agents, How AI helps, Settings and Architecture screens. Every number opens the records behind it. Queries run in the browser with DuckDB-Wasm. Built for Safari on iPhone, iPad and Mac, and works in Chrome, Android and Firefox. Follows the device's light or dark setting |
| **Ask your data** | Plain-English questions answered from seven approved views, with the SQL shown. A guard parses every query into DuckDB's syntax tree and allows only a single `SELECT` over those views, in a sealed database with a row limit and a timeout. Reviewed questions answer by rules; the Analyst model only answers the rest, and its figure must appear in a query that ran |
| **Slack** | One app with several bot personas: a receiver that checks Slack's signature, a queue, and a worker that answers mentions, takes approvals from leads and owners only, and chimes in only where a channel allows it. It never reads channel history |
| **MCP server** *(in progress)* | Scope's own numbers for any MCP client: four read-only tools (snapshot, metric with its records, insights, client health) over Streamable HTTP, stateless, with validated input |
| **Backend** | A data lake and pipeline (sync → transform → metrics → notify) run nightly by Step Functions; one DynamoDB table; Cognito sign-in with owner, lead and member roles; an API reachable only through CloudFront; a connector registry. Deployed by CDK, checked by a cost guard |

## What comes next

| | |
|---|---|
| **MCP server** | The other five tools (pipeline risks, ask-your-data, pending approvals, hours saved, readiness), then auth and a public endpoint for a client's own AI tools |
| **Live CRMs** | HubSpot first, then Pipedrive, through the same connector interface and contract tests the fixture connector passes today |
| **Client deployment** | The CDK template deployed into a client's own AWS account, with the Slack app installed |

## How it is built

What runs today. Each client gets its own copy in its own AWS account, and AI stays off until a deployment turns it on.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
  <img src="docs/images/architecture-light.svg" alt="Scope's architecture as built. The owner and team use the Scope web app, which signs in with Cognito and calls CloudFront; CloudFront forwards signed /api calls to the API function. EventBridge Scheduler starts the nightly pipeline, which pulls the CRM read-only into the S3 data lake and writes insight cards to the DynamoDB ops table, and starts each agent; agents read the lake, propose changes into the ops table and call Amazon Bedrock only if models are turned on. Slack events go through a signature-checking receiver and an SQS queue to a Slack worker that answers, records approvals and posts back to Slack. Everything except the owner, the CRM and Slack runs in AWS us-east-2, one deployment per client." width="100%">
</picture>

<sub>Every box and arrow is checked against the code. How it is made and rebuilt: [docs/architecture/diagram](docs/architecture/diagram/README.md).</sub>

The full design, including what is still being built (the MCP server for your own AI tools):

```mermaid
flowchart LR
  CRM[HubSpot / Pipedrive] --> SYNC[Sync Lambdas]
  SYNC --> LAKE[(S3 data lake)]
  LAKE --> DUCK[DuckDB transforms<br/>on Lambda]
  DUCK --> LAKE
  LAKE --> AGENTS[Agents<br/>Strands on Lambda]
  AGENTS --> DDB[(DynamoDB)]
  AGENTS <--> SLACK[Slack]
  LAKE --> WEB[React app<br/>DuckDB in the browser]
  DDB --> WEB
  DDB --> MCP[MCP server]
  MCP --> TOOLS[Your AI tools]
```

- **Frontend:** React, TypeScript, DuckDB-Wasm. Dashboards query data inside the browser, so filtering never calls the backend.
- **Backend:** Python on AWS Lambda, Step Functions, EventBridge Scheduler, SQS, DynamoDB, S3, Cognito, CloudFront.
- **Agents:** Strands Agents SDK with Amazon Bedrock models, a monthly token budget, and a human approval step before anything changes.
- **Infrastructure:** AWS CDK. One template deploys a complete copy per client into the client's own AWS account.
- **Cost:** designed to stay inside AWS always-free allowances. The only expected spend is model tokens.

### Key engineering decisions

Each was weighed against alternatives before any code was written; the full trade-offs are in [design §4](docs/superpowers/specs/2026-12-02-scope-design.md#4-approaches-considered) and every later change is in the [decision log](docs/superpowers/specs/2026-12-02-scope-design.md#23-decision-log).

| Decision | Chosen | Rejected, and why |
|---|---|---|
| How a client gets Scope | One copy per client, from one template, in the client's AWS account | A hosted multi-tenant app: the builder would hold every client's CRM data and bill, and tenant isolation becomes the hardest problem |
| Compute | Lambda and always-free serverless services | Fargate and EC2: no always-free allowance, and they add network cost |
| Where analytics run | DuckDB in Lambda for transforms, DuckDB-Wasm in the browser for dashboards | Athena (billed per scan, slow for small interactive queries); DuckDB on Lambda only (every chart click costs a call) |
| Agent runtime | Strands Agents SDK on Lambda, Amazon Bedrock models | A hand-rolled loop (reinvents tool calling and retries); Bedrock AgentCore kept as the upgrade path |
| Front door | CloudFront in front of S3 and IAM-only Lambda function URLs | API Gateway: no always-free allowance, and function URLs cost nothing beyond Lambda |
| Team chat | One Slack app with several bot personas, behind a chat adapter | A built-in chat: Scope is not a Slack replacement |

### Security, built in

- **Human approval for every write.** Connector writes refuse anything without a matching, unused approval; outside MCP write tools are never called, they become proposals.
- **Sign-in and roles.** Cognito with owner, lead and member roles and PKCE in the browser; the API returns 401 without a valid token and 403 for a member on lead or owner routes.
- **Small attack surface.** The API's function URL requires IAM, so only CloudFront can call it; Slack requests are signature-checked; S3 buckets are private.
- **Least privilege, tested.** CDK tests fail on wildcard IAM resources and on any function without a reserved-concurrency ceiling, a 14-day log group and an error alarm.
- **Untrusted input stays data.** Anything an outside MCP server returns reaches the model inside untrusted-data markers; ask-your-data SQL is parsed and allowlisted before it runs.
- **No stored keys.** GitHub deploys through OIDC to a role limited to the demo environment; contact emails are hashed in the lake.

## Run it locally

Needs Python 3.13 with [uv](https://docs.astral.sh/uv/), Node 22.12+ and pnpm 10. Nothing here talks to AWS: the Makefile strips AWS credentials before any CDK step.

```sh
make install        # Python and Node dependencies
make check          # lint, types, all unit tests, cdk synth, and the cost guard (what CI runs)
make web            # build the demo data and the web app into apps/web/dist
make e2e            # the demo in real browsers (E2E_BROWSERS=chromium locally)
make mcp-local      # the MCP server on http://127.0.0.1:8000/mcp over the demo data
```

| Folder | What lives there |
|---|---|
| [`apps/web`](apps/web) | The React app: one codebase, a demo build on static files and a client build behind sign-in |
| [`services/`](services) | Python packages: `common` (model, store), `connectors`, `pipeline` (sync, transform, metrics, insights), `api`, `agents`, `slack`, `mcp` |
| [`data/`](data) | The seed generator, SQL transforms, the metric catalogue and the ask-your-data views |
| [`infra/`](infra) | AWS CDK stacks, the approved-services list, per-client config and deploy scripts |
| [`docs/`](docs) | Design, build plan, architecture, phase reviews, runbooks, status |

**CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on every pull request: `make check`, the DynamoDB access-pattern tests against DynamoDB Local, a Lambda bundle smoke test, and the Playwright suite in WebKit, Chromium and Firefox. `main` is protected; every change arrives through a pull request that follows the [cycle template](.github/pull_request_template.md).

## How this project is built

Scope is also a record of how I approach software engineering. Every phase, and every task inside it, goes through the same cycle, and each stage leaves an artifact in this repository:

```mermaid
flowchart LR
  P[Plan] --> D[Design] --> B[Build] --> T[Test] --> S[Ship] --> R[Review]
  R -. lessons feed the next plan .-> P
```

| Stage | Where to see it |
|---|---|
| **Plan** | [Intent, users, goals, and anti-goals](docs/superpowers/specs/2026-12-02-scope-design.md#1-intent): what Scope is for, and what would make it a failure even if it worked. [Build plan](docs/build-plan.md): ten phases, each ending in something demoable |
| **Design** | [Approaches considered](docs/superpowers/specs/2026-12-02-scope-design.md#4-approaches-considered) with trade-offs, architecture, data model, security, [cost guardrails](docs/superpowers/specs/2026-12-02-scope-design.md#18-cost-guardrails), [risks](docs/superpowers/specs/2026-12-02-scope-design.md#20-risks-and-open-questions), and a [decision log](docs/superpowers/specs/2026-12-02-scope-design.md#23-decision-log) |
| **Build** | One pull request per task group, written by AI coding models under [working rules](AGENTS.md) I set; every PR follows the [cycle template](.github/pull_request_template.md) |
| **Test** | Acceptance checks for every task; tests written first; CI runs lint, types, tests, infrastructure synth, and a [cost guard](infra/approved-services.json) that blocks expensive AWS services |
| **Ship** | The public demo (from Phase 2); the README never claims something that isn't built |
| **Review** | [Phase reviews](docs/reviews/) with what was verified, what surprised us, and a "what I built and why" note; [STATUS](docs/STATUS.md) hands off the exact next task |

**Foresight is a habit here, not a phase.** Every pull request records what future problem it heads off, what room it leaves for later, which risks moved, and what comes next. The [architecture overview](docs/architecture/README.md) collects the views and decisions in one place.

The full process, with a worked example of a constraint that arrived mid-build, is in [docs/engineering-process.md](docs/engineering-process.md).

**What was settled before any code was written:** who Scope is for and what it must never do; four alternatives for deployment, compute, agent runtime, and analytics, each with a recorded choice; a data model; every AWS service checked against its always-free allowance; ten risks with a position on each; and a learning track so I can explain every service in the diagram.

## Building a strong foundation

Scope is meant to be offered to companies with different systems, so it is not one size fits all. The foundation has four planned plug-in points ([design §7.1](docs/superpowers/specs/2026-12-02-scope-design.md#71-extensibility-plug-in-points)):

| Plug-in point | What it allows | Phase |
|---|---|---|
| Connector registry | Each connector declares its kind (CRM, accounting, ticketing…) and capabilities; each client picks theirs in config | 3 |
| Tool registry for agents | New agent tools without changing the agent runner | 5 |
| Scope as an MCP client | A client's existing MCP servers plug in, allowlisted and read-only by default | 5 |
| MCP-backed connector | A client system read through its MCP server, held to the same contract tests | 9 |

Built so far: the `CrmConnector` interface, the contract suite every connector must pass, and the connector registry, which validates each deployment's connector list in CI; the agents' tool registry; Scope as an MCP client, where only allowlisted hosts are reached, a client's write tools become proposals, and anything a server returns is treated as data; and the core of Scope's own MCP server, with four read-only tools. Whatever plugs in, three things stay fixed: no write without a person's approval, no new paid services, and outside servers are untrusted.

## Design principles

1. No agent changes anything without a person approving it.
2. Every number traces back to the records behind it.
3. Bots stay quiet unless they have something useful to say.
4. No surprise bills, for the client or the demo.
5. Plain language for business owners, not dashboards for analysts.

## Documents

| Document | What it covers |
|---|---|
| [Design](docs/superpowers/specs/2026-12-02-scope-design.md) | Intent, constraints, architecture, data model, agents, Slack, MCP, security, cost, risks |
| [Build plan](docs/build-plan.md) | Ten phases, each with tasks and acceptance checks |
| [AWS mentorship track](docs/aws-mentorship.md) | What to learn and practise by hand in each phase |
| [Engineering process](docs/engineering-process.md) | The plan → design → build → test → ship → review cycle, with a worked example |
| [Brand and styling guide](docs/brand-guide.md) | Colours, type, contrast, and design tokens: Atlas styling, Amazon-orange brand, DuckDB-yellow backend, React-blue frontend, AWS Amplify illustration palette |
| [Architecture overview](docs/architecture/README.md) | System views, quality goals, decisions, and the seams left for later |
| [Phase reviews](docs/reviews/) | What each phase delivered and what it taught |
| [Client demo kit](docs/demo/README.md) | The walkthrough video and the three slides, and how to record them again |
| [Status](docs/STATUS.md) | Where the build is now |
| [AGENTS.md](AGENTS.md) | Working rules for AI models contributing to this repository |

## Roadmap

| Phase | Outcome | Status |
|---|---|---|
| 0 | Foundations: AWS account guardrails, project scaffold, CI | Mostly done: account with a spend limit and budgets, CI, cost guard, and the demo deploy; the remaining CDK step is in [STATUS](docs/STATUS.md) |
| 1 | Seeded data and the common model | Done ([review](docs/reviews/phase-1.md)) |
| 2 | Public demo, version 1 | Live, tested in Safari (WebKit), Chrome and Firefox ([review](docs/reviews/phase-2.md)) |
| 3 | Backend core: sign-in, API, lake, nightly pipeline | Built and tested; not deployed ([review](docs/reviews/phase-3.md)) |
| 4 | All four insights and the readiness check | Live on the demo ([review](docs/reviews/phase-4.md)) |
| 5 | Agents, approvals, hours saved | Built and tested; live model test passed; demo runs on rules ([review](docs/reviews/phase-5.md)) |
| 6 | Ask-your-data | Live on the demo (reviewed questions, no AI); Analyst built and tested, not deployed ([review](docs/reviews/phase-6.md)) |
| 7 | Slack | Built and tested; the demo shows a day of Slack from the real bot; not installed or deployed ([review](docs/reviews/phase-7.md)) |
| 8 | MCP server | In progress: the core with four read-only tools is built and tested locally ([STATUS](docs/STATUS.md#phase-8-tasks)) |
| 9 | Live HubSpot and Pipedrive | Not started |
| 10 | Client deployment and hardening | Not started |

**Live demo:** [d2xvb8ftrwrxk8.cloudfront.net](https://d2xvb8ftrwrxk8.cloudfront.net), on generated data for three made-up companies ([runbook](docs/runbooks/web.md)).

## License

[MIT](LICENSE). The demo data is generated; no company or person in it is real.
