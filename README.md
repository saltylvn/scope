# Scope

**An elevated view of your business, with AI agents that do the follow-up.**

Scope is a web app and a set of AI agents for small service and professional-services companies. It connects to the CRM a business already uses, turns it into a handful of numbers an owner can trust, and puts agents on top that explain what changed, recommend what to do about it, and handle routine follow-up, with a person approving every action. The team talks to it in Slack.

It is built to bring small and mid-size businesses into the agentic age without an engineering team, and to run almost entirely on AWS always-free services.

> **Status: Phase 0 (foundations) in progress.** Repository scaffold, CI, and a cost guard that blocks unapproved AWS services are in place. No product features are built yet. This README is updated at the end of every build phase. See [docs/STATUS.md](docs/STATUS.md).

## What it will do

| | |
|---|---|
| **Insights** | Weekly business review · forecast and goal pacing · speed-to-lead · client health and renewal risk |
| **Agents** | Pipeline hygiene agent · ask-your-data in plain English · approval queue for every action |
| **On-ramp** | AI readiness check · agent library you switch on without code · hours-saved tracker |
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
| [Status](docs/STATUS.md) | Where the build is now |
| [AGENTS.md](AGENTS.md) | Working rules for AI models contributing to this repository |

## Roadmap

| Phase | Outcome | Status |
|---|---|---|
| 0 | Foundations: AWS account guardrails, project scaffold, CI | Not started |
| 1 | Seeded data and the common model | Not started |
| 2 | Public demo, version 1 | Not started |
| 3 | Backend core: sign-in, API, lake, nightly pipeline | Not started |
| 4 | All four insights and the readiness check | Not started |
| 5 | Agents, approvals, hours saved | Not started |
| 6 | Ask-your-data | Not started |
| 7 | Slack | Not started |
| 8 | MCP server | Not started |
| 9 | Live HubSpot and Pipedrive | Not started |
| 10 | Client deployment and hardening | Not started |

**Live demo:** coming in Phase 2.
