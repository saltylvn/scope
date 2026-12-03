# Scope

**An elevated view of your business, with AI agents that do the follow-up.**

Scope is a web app and a set of AI agents for small service and professional-services companies. It connects to the CRM a business already uses, turns it into a handful of numbers an owner can trust, and puts agents on top that explain what changed, recommend what to do about it, and handle routine follow-up, with a person approving every action. The team talks to it in Slack.

It is built to bring small and mid-size businesses into the agentic age without an engineering team, and to run almost entirely on AWS always-free services.

> **Status: Phases 1–4 are built and tested; nothing is deployed yet.** Seeded data, the common model and metrics, the demo web app, the backend (sign-in, API, lake, nightly pipeline), and all four insights with the AI readiness check pass their tests in CI. Going live waits on the AWS account setup (Phase 0). This README is updated at the end of every build phase. See [docs/STATUS.md](docs/STATUS.md).

<p>
  <img src="docs/images/demo-mac-light.png" alt="Scope demo on a Mac: Overview with pace against the quarter's goal and insight cards with a next step" width="68%">
  <img src="docs/images/demo-iphone-light.png" alt="Scope demo on an iPhone" width="26%">
</p>

## What's built

| | |
|---|---|
| **Data** | Three invented companies (two HubSpot-shaped, one Pipedrive-shaped) with planted problems; one common model; SQL transforms; 15 metrics, each defined once and checked against a hand calculation |
| **Insights** | Forecast and goal pacing with the deals that close the gap · speed-to-lead in business hours · client health with reasons · a weekly review against the 8-week average · insight cards with a next step · goals you set in Settings |
| **AI readiness** | Five data-quality areas scored 0–100 in SQL, the three fixes that matter most, and which agents are safe to switch on |
| **Demo app** | Overview, Pipeline, Leads, Clients, Weekly review, Readiness, Settings and Architecture screens. Every number opens the records behind it. Queries run in the browser with DuckDB-Wasm. Built for Safari on iPhone, iPad and Mac, and works in Chrome, Android and Firefox. Follows the device's light or dark setting |
| **Backend** | A data lake and pipeline (sync → transform → metrics → notify) run nightly by Step Functions; one DynamoDB table; Cognito sign-in with owner, lead and member roles; an API reachable only through CloudFront; a connector registry. Deployed by CDK, checked by a cost guard |

## What it will do

| | |
|---|---|
| **Insights** | A written weekly summary from the briefing agent, on top of the rule-based review |
| **Agents** | Pipeline hygiene agent · ask-your-data in plain English · approval queue for every action |
| **On-ramp** | Agent library you switch on without code, gated by the readiness check · hours-saved tracker |
| **Where it lives** | A React web app · Slack bots that post, answer, and chime in · an MCP server for your own AI tools |
| **Plugs into** | HubSpot first, then Pipedrive, through one connector interface |

## How it is built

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

Built so far: the `CrmConnector` interface, the contract suite every connector must pass, and the connector registry, which validates each deployment's connector list in CI. Whatever plugs in, three things stay fixed: no write without a person's approval, no new paid services, and outside servers are untrusted.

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
| [Status](docs/STATUS.md) | Where the build is now |
| [AGENTS.md](AGENTS.md) | Working rules for AI models contributing to this repository |

## Roadmap

| Phase | Outcome | Status |
|---|---|---|
| 0 | Foundations: AWS account guardrails, project scaffold, CI | In progress: scaffold, CI, and cost guard done; AWS account steps pending |
| 1 | Seeded data and the common model | Done ([review](docs/reviews/phase-1.md)) |
| 2 | Public demo, version 1 | Built and tested in Safari (WebKit), Chrome and Firefox; not deployed ([review](docs/reviews/phase-2.md)) |
| 3 | Backend core: sign-in, API, lake, nightly pipeline | Built and tested; not deployed ([review](docs/reviews/phase-3.md)) |
| 4 | All four insights and the readiness check | Built and tested on the demo; not deployed ([review](docs/reviews/phase-4.md)) |
| 5 | Agents, approvals, hours saved | Not started |
| 6 | Ask-your-data | Not started |
| 7 | Slack | Not started |
| 8 | MCP server | Not started |
| 9 | Live HubSpot and Pipedrive | Not started |
| 10 | Client deployment and hardening | Not started |

**Live demo:** not deployed yet. It goes live on CloudFront once the AWS account is set up ([runbook](docs/runbooks/web.md)).
