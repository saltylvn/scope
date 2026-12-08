# Status

**Last updated:** 2026-12-08
**Current phase:** 0 — Foundations (done except `Scope` backend checks) · 1 — done · 2 — **demo live** at https://d2xvb8ftrwrxk8.cloudfront.net (2026-12-03) · 3 — code complete, not deployed · 4 — done on the demo, not deployed · 5 — **code complete** (2026-12-03): live model test passed, hard stop and MCP client built; not deployed · 6 — **done on the demo** (2026-12-04): Ask screen on reviewed questions; Analyst built, not deployed · 7 — code complete, not installed · 8 — **in progress** (2026-12-07): 8.1a MCP server core built locally
**Next task:** deploy `Scope` (runbook `docs/runbooks/backend.md`, open questions 4 and 5) to run the Phase 3 checks that need a real account. **Builder's next task: Phase 8.1b** (the other five tools of design §11), then Lambda wiring for the MCP app. **Owner task before merging 8.1a:** run the MCP Inspector against `make mcp-local` (command in the PR). Owner tasks from Phase 7: 7.9 (Slack's API terms, risk R1), then create the Slack app and turn it on (runbook `docs/runbooks/slack.md`). Carried over from Phase 6: wire `/api/ask` to the Analyst and `AskCap` in a client deployment. (The CloudFront flat-rate Free plan is not available on this account type; the demo stays inside the always-free allowance, runbook `web.md` §2.)

## Phases

- [ ] 0 Foundations
- [x] 1 Seeded data and the common model ([review](reviews/phase-1.md))
- [x] 2 Public demo, version 1: live at https://d2xvb8ftrwrxk8.cloudfront.net ([review](reviews/phase-2.md))
- [x] 3 Backend core: code complete, not deployed ([review](reviews/phase-3.md))
- [x] 4 Insights complete: done on the demo, not deployed ([review](reviews/phase-4.md))
- [x] 5 Agents, approvals, and hours saved: code complete; live model test passed 2026-12-03; not deployed ([review](reviews/phase-5.md))
- [x] 6 Ask-your-data: done on the demo (reviewed questions, no AI); Analyst built, not deployed ([review](reviews/phase-6.md))
- [x] 7 Slack: code complete, not installed or deployed; 7.9 is the owner's ([review](reviews/phase-7.md))
- [ ] 8 MCP server: 8.1a (core, 4 tools) built locally
- [ ] 9 Live CRMs
- [ ] 10 Client deployment and hardening

## Phase 0 tasks

| # | State | Notes |
|---|---|---|
| 0.1 | Done | 2026-12-03: "Sign up for AWS (new)" account, root MFA, upgraded to the Paid plan, $20/month spend limit. No Identity Center: it needs advanced features, which remove the spend limit (design §23); setup runs in CloudShell |
| 0.2 | Done | 2026-12-03: budgets `scope-monthly-10` and `scope-annual-25` |
| 0.3 | Done | uv + ruff + pytest; pnpm workspace (apps/web, infra) + eslint + vitest; `make check` passes locally |
| 0.4 | Partly done | CDK app with one empty stack; `cdk synth` runs in `make check` with AWS credentials stripped. Bootstrapped in `us-east-2` from CloudShell on 2026-12-03; `ScopeWeb` deployed. Destroy test still to do (10.4) |
| 0.5 | Done | `infra/approved-services.json` (approved + forbidden types) and a guard run on every synthesized template. Also blocks on-demand DynamoDB, Lambda in a VPC, provisioned concurrency. A test adds a NAT gateway and proves the guard catches it |
| 0.6 | Done | 2026-12-03: `infra/scripts/create-deploy-role.sh` (role `scope-github-deploy`, demo environment only); repository variable set; the Deploy demo workflow uploaded the site |
| 0.7 | Done | This file, linked from README |

## Phase 1 tasks

| # | State | Notes |
|---|---|---|
| 1.1 | Done | `services/common/scope_common/model.py`: seven tables as pydantic models with lineage columns, UTC timestamps, enums, hashed contact emails; Arrow/Parquet schemas generated from the models |
| 1.2 | Done | `data/seed/scope_seed`: three invented companies (two HubSpot-shaped, one Pipedrive-shaped); deterministic by seed and date; plants stale deals, past-due deals, slow and waiting leads, one quiet client before a renewal, and two drifting clients. Tests find each problem from the raw files independently of the generator. `make seed` writes `dist/seed/` (~600 KB) |
| 1.3 | Done | `services/connectors`: `CrmConnector` interface, a contract suite every connector must pass, and the fixture connector. Writes refuse anything without a matching, unused human approval. Design choices recorded in design §7 |
| 1.4 | Done | `scope_connectors/mapping`: HubSpot and Pipedrive onto the common model; closed deals normalised to `closed_won`/`closed_lost` in both |
| 1.5 | Done | `data/sql/curated`, `data/sql/marts`, run by `scope_pipeline.transform`; `make demo-data` writes `dist/demo/` in about a second, marts tens of KB |
| 1.6 | Done | `data/metrics.yaml` (14 metrics) and `scope_pipeline.metrics`; each checked against a hand calculation |

## Phase 2 tasks

| # | State | Notes |
|---|---|---|
| 2.1 | Done locally | Console-style shell (top bar with company switcher, side nav / phone tabs, breadcrumbs, help panel, records split panel), demo banner. App shell is ~124 KB gzipped and paints headline numbers from `snapshot.json` before the database loads. "Under 3 seconds on a cold cache" to measure on CloudFront after 2.5 |
| 2.2 | Done locally | `DataSource` interface; demo source fetches JSON and Arrow IPC marts; DuckDB-Wasm in a Web Worker, lazy, one connection per company, extension downloads off. Engine ~8 MB compressed (36 MB raw): precompress at upload in 2.6. Chromium tested here; WebKit (Safari) and Firefox run in CI |
| 2.3 | Done locally | Overview, Pipeline, Leads, Clients through one set of hooks. All 14 metrics computed by DuckDB-Wasm equal the Python snapshot for all three companies (Node test) |
| 2.4 | Done locally | Every metric with a records query opens its rows; tables sort, filter, and page |
| 2.5 | Code done, not deployed | `infra/lib/web-stack.ts` (`ScopeWeb`): private bucket, OAC, SPA fallback, price class 100, managed security headers; no Lambda or custom resource. Synth and tests pass. The flat-rate Free plan is chosen in the console after deploy (runbook `docs/runbooks/web.md`) |
| 2.6 | Code done, inactive | `.github/workflows/deploy.yml` + `infra/scripts/upload-site.sh`: on push to `main` and daily; gzip-precompressed engine, cache headers, one `/*` invalidation. Runs only once the repository variable `AWS_DEPLOY_ROLE_ARN` is set (task 0.6) |
| 2.7 | Done locally | Architecture page with the demo and client diagrams and the free-tier budget |

## Phase 3 tasks

All code is written and tested locally and in CI. Nothing is deployed: each acceptance check that needs a real account is listed in `docs/runbooks/backend.md` and runs after owner tasks 0.1, 0.2 and 0.4.

| # | State | Notes |
|---|---|---|
| 3.1 | Code done, not deployed | Private data bucket; `raw/` expires after 90 days (CDK test). "Objects expire in a test prefix" is checked after deploy |
| 3.2 | Done locally | `scope_common/store.py` + `table_schema.json`; table 10/10 + index 5/5. Access-pattern tests pass on moto here and on DynamoDB Local in CI. Key design: `docs/architecture/operational-table.md` |
| 3.3 | Done locally | Transform function copies `raw/` to `/tmp`, runs the same SQL, writes curated, Parquet and Arrow marts back (no `httpfs`, design §23). Bundle 181 MB unzipped (limit 250); `make lambda-smoke` builds the demo from the trimmed bundle alone, in CI |
| 3.4 | Done locally | `scope_pipeline/sync.py`: full daily snapshot into `raw/<source>/<object>/dt=.../part-NNNNN.json.gz`, resumable from a saved cursor, no record written twice (tests) |
| 3.5 | Code done, not deployed | Standard workflow sync → transform → metrics → notify; Scheduler nightly at 10:23 UTC. A full run against fake S3/DynamoDB gives exactly the demo's numbers (test). ~6 transitions a run, ~180 a month of 4,000: to confirm after the first real execution |
| 3.6 | Code done, not deployed | Cognito Essentials, invite-only, groups owner/lead/member; browser sign-in with PKCE (`apps/web/src/data/auth.ts`, tests incl. the RFC 7636 vector) |
| 3.7 | Done locally | `services/api/scope_api`: 401 without or with a bad token, 403 for a member on lead/owner routes, 5-minute mart links (tests). Function URL requires IAM; only CloudFront can call it |
| 3.8 | Done locally | `ApiDataSource` + `VITE_SCOPE_MODE=client` build (`make web-client`); Settings → System health, also in the public demo from the demo build's real step times |
| 3.9 | Done | CDK tests: every function has reserved concurrency (sum 9), a 14-day log group, an error alarm; plus a workflow alarm (6 of 10 free); no wildcard IAM resources |
| 3.10 | Done | `scope_connectors/registry.py`: `kind`, reads, writes, enabled; unknown or not-yet-available connectors fail validation; every `infra/config/*.json` is validated in CI |

## Phase 4 tasks

Built and tested on the three demo companies. The client-deployment checks run after deploy (runbook `docs/runbooks/backend.md`, rows 4.x).

| # | State | Notes |
|---|---|---|
| 4.1 | Done locally | Settings → Revenue goal. A saved goal reruns pace and the gap in the browser at once (DuckDB swaps the `goals` table and reruns the 3 metrics that use it). Demo: kept in the visitor's browser. Client: `PUT /api/goals` (lead or owner) with the body hash CloudFront needs; audited. `PUT /api/settings` for the owner |
| 4.2 | Done | Forecast and gap card on Pipeline, with the deals that close the gap; new metric `forecast_upside` (15 metrics), checked by hand |
| 4.3 | Done | Business minutes in the org's time zone and hours (`timeZone` in the deployment config; settings in the table); overdue badge; planted slow leads stay slow |
| 4.4 | Done | Every red or yellow client lists its reasons; owner changes wait for Phase 9 (no owner history yet) |
| 4.5 | Done locally | Cards built by `insights.py`, stored as `INSIGHTS` and `app/insights.json`, shown on Overview |
| 4.6 | Done locally | Readiness mart (13 SQL checks, 5 areas) + `readiness.py`; Readiness screen. Scores: Lumen & Lark 93, Ridgeline 81, Cedar & Pine 78; 5, 4 and 2 of 5 agents safe to switch on |
| 4.7 | Done locally | Weekly review screen: last 4 weeks, top changes against the 8-week average; narrative in Phase 5 |

Also fixed: a Phase 3 bug where CloudFront sent the API's 403s to the app's page (only 404 now goes there; the API answers 503 before the first run).

## Phase 5 tasks

Everything runs with **models off** (`MODEL_PROVIDER=none`): each agent falls back to its rules, so nothing here calls Bedrock or costs money until the owner turns models on. 136 Python and 65 web tests pass; no test calls Bedrock (recorded replies only).

| # | State | Notes |
|---|---|---|
| 5.1 | Done | `services/agents/scope_agents/approved_models.json` is the one list: Nova Micro (small), Nova Lite (main), Nova 2 Lite, `us.` profiles only. Python refuses any other model id; CDK grants `bedrock:InvokeModel` on those profile and foundation-model ARNs only, and only when `agents.modelProvider` is `bedrock`. `RecordedModel` (a Strands model playing scripted turns) drives every test. **Smoke test passed 2026-12-03** (`make model-smoke`, owner-approved, short-term Bedrock API key): Nova Micro ran pipeline hygiene (7 proposals, 3 of them filled by the check), Nova Lite wrote a briefing whose numbers all passed the check. A run costs about $0.0005; the five runs that day cost about $0.0015 of credits |
| 5.2 | Done locally | `Budget`: one DynamoDB item per month, worst case reserved with one conditional update (`committed <= limit - cost`), settled to reported usage; 80% alert once (SNS); a call that would cross the limit is never made and the agent falls back to rules. `GuardedModel` applies the budget and the step limit before every model turn. A Bedrock-only AWS Budget emails at 80% and 100% when models are on. At 100% the budget's action (`AWS::Budgets::BudgetsAction`, owner-approved 2026-12-03, free for the first two) attaches a deny-InvokeModel policy to the agents' role; the owner reverses it in the Budgets console after the month resets |
| 5.3 | Done locally | YAML definitions in `services/agents/definitions/`; a test adds an agent from a file alone. Shared runner: Strands loop, a code check after every model run, rule fallback; run history in RUNS with turns, tokens, cost and tool calls. Agents Lambda + one EventBridge schedule per agent in the company's time zone |
| 5.4 | Done locally | Tool registry: `get_metric`, `list_records` (capped at 15), `propose_action`, `get_weekly_review`; bad input returns the valid choices. `execute_write` refuses anything not approved (test) and re-reads the action from the store |
| 5.5 | Done locally | Approvals: pending → approved/rejected → executed/failed, conditional writes so two people cannot both decide, edit (wording only), audit entry for each step with who and when. API `GET/PUT /api/actions` (lead or owner decides). Approvals screen |
| 5.6 | Done locally | Pipeline hygiene: model drafts follow-ups; the check fills any stale or past-due deal it missed with a rule proposal. Planted stale deals all get one (test) |
| 5.7 | Done locally | Briefing: every number in the narrative must be written in the review, or the plain review is used (tests with a good and an invented number) |
| 5.8 | Done locally | Lead watch and client watch run on rules only (no model cost); planted waiting leads and drifting clients are flagged; one open proposal per record |
| 5.9 | Done locally | Agents screen (library, on/off state, latest run, time saved); `PUT /api/agents` (owner) turns an agent off, and the next run does nothing (test). On/off switch on each agent (owner only; a lead sees why it was refused; the demo keeps switches in the browser) |
| 5.10 | Done locally | Hours saved: plain sums over approved items and written reports, editable minutes per agent; totals equal the sum (test) |
| 5.11 | Done | Demo output built with models off (`scope_agents.demo`, `agents.json`), $0. Owner decision 2026-12-03: the public demo stays rules-only (no batch model output) |
| 5.12 | Done locally | `scope_agents/outside_tools.py`: a deployment allowlist of exact hosts (`agents.mcpAllowlist` in its config, `MCP_ALLOWLIST`, **empty by default**), https only; a client's `settings.mcp_servers` names each server's read and write tools, and only those are exposed; a write tool is never called, it creates a pending proposal; read output goes to the model inside untrusted-data markers, capped at 4,000 characters, with markers inside it neutralised. Tests run a real MCP server in memory: a write proposes and never reaches the server, a refused server is never contacted, an agent that follows an injected instruction still only proposes. Executing an approved outside write is not built yet (no client needs it) |
| 5.13 | Done locally | "How AI helps" screen (`/:org/how-ai-helps`), built for client demos at the owner's request 2026-12-03: three 16:9 pictures drawn from the org's real agents and approvals. (1) One agent's loop: wakes, reads, rules or AI, checks itself, drafts, you decide. (2) How Scope connects: CRM and MCP tools, read-only connectors, data, agents, approvals, Bedrock and the guardrails. (3) Live feed of today's runs with what waits, time saved, changes made without approval (0) and AI cost. Each saves as a 2400 × 1350 still PNG with the brand fonts embedded (`lib/saveVisual.ts`); "Save all" saves the three. Motion pauses on request and is off for reduced motion. Exports for Cedar & Pine are in `docs/images/how-ai-helps-*.png`. No new dependency, $0 |

## Phase 6 tasks

The public demo answers Ask with rules only ($0). The Analyst model path is built and tested with recorded replies; nothing calls Bedrock.

| # | State | Notes |
|---|---|---|
| 6.1 | Done | Seven approved views in `data/metrics.yaml` (`views:`), one SELECT each over the marts; `docs/architecture/ask-views.md` and the bundled `apps/web/src/data/ask.generated.json` are generated (`python -m scope_pipeline.ask --docs`) and a test fails if either is stale |
| 6.2 | Done (server) | `scope_pipeline/ask.py`: DuckDB parses the SQL to its syntax tree; only a single SELECT over the views passes, with allowlisted functions and expressions; no schema names, table functions, sampling, clock or settings. Runs in a sealed in-memory DuckDB (no external access, configuration locked), wrapped in a row limit (200), stopped at 5 s. `data/ask/hostile.json`: 60 hostile inputs all refused and never run; 9 good queries pass. A refusal says how to fix the query. Server-only, because DuckDB-Wasm has no JSON extension: the browser runs only reviewed rule SQL |
| 6.3 | Done on the demo | 23 reviewed questions (`data/ask/questions.yaml`); the 20-question benchmark (`data/ask/benchmark.yaml`) is answered correctly for all three companies, each checked against a metric or independent SQL; the browser gives the same answers as Python (node test). Analyst agent (`analyst.yaml`, `scope_agents/analyst.py`): `run_query` tool through the guard; its answer is refused unless the SQL ran and the figure is in the result. Ask screen (`/:org/ask`): figure, period, "How this was calculated" with the SQL, examples |
| 6.4 | Done | `AskCap`: a global daily cap, one conditional DynamoDB write per model question, resets each day (test); a capped or models-off question gets the worked examples; rule answers never use the cap. The demo's cap is 0 (rules only) |

## Phase 7 tasks

Nothing installed in Slack, nothing deployed, no model calls. $0.

| # | State | Notes |
|---|---|---|
| 7.1 | Done (not installed) | `ChatAdapter` (`post`, `reply`, `ask_approval`, `update`, `tell`, `on_message`) and `SlackAdapter`; the client allows only `chat.postMessage`, `chat.postEphemeral`, `chat.update`. Manifest `services/slack/manifest.yaml`. Installing it in the owner's workspace is a runbook step |
| 7.2 | Done (not deployed) | `receiver.py`: signature (HMAC-SHA256, 5-minute window, constant-time), URL check, queue, 200 at once; forged, stale and replayed requests refused (tests). CDK: public function URL, SQS queue with a dead-letter queue (3 tries) and an alarm, worker with partial batch failures; receiver and worker 1 concurrent each, API 5 → 3 |
| 7.3 | Done | Personas per agent with `chat:write.customize` (verified 2026-12-04): Scope Analyst, Scope Briefing, Scope Pipeline, Scope Approvals, Scope |
| 7.4 | Done (not deployed) | `posts.py` and three EventBridge schedules: findings 6:45 weekdays, review Monday 8:00, lead alerts hourly 9:20–16:20 weekdays, each to its configured channel; a missing channel is skipped with a reason |
| 7.5 | Done | Mentions answered in thread by the Analyst: all 20 benchmark questions give the same figure from Slack as on the Ask screen (test) |
| 7.6 | Done | Approve and Reject buttons; only people mapped to a lead or owner can decide (others get an ephemeral refusal); the message is updated to "Approved by …"; a decision in the app updates the Slack message (tests) |
| 7.7 | Done | Chime-in: off by default per channel, stage 1 rules, stage 2 `chime_in` agent (quiet when models are off), thread-only, one per thread, daily cap, a "not helpful" reaction mutes the topic for 7 days; a code check on the reply. A test fails if `conversations.history` or `conversations.replies` appears anywhere |
| 7.8 | Done on the demo | Slack screen (`/:org/slack`): a day of `#sales` recorded from the real worker with a fake transport (`scope_slack.demo`, run by `make demo-data`) |
| 7.9 | Owner | Read Slack's API terms and record the answer to risk R1 in the design |

## Phase 8 tasks

| # | State | Notes |
|---|---|---|
| 8.1a | Done locally | `services/mcp/scope_mcp`: `mcp==2.3.0` (pinned; already in `uv.lock` via Strands, verified in SLTY-40), Streamable HTTP, protocol 2026-07-28, stateless (`stateless_http=True`, JSON responses, no session id). Four read-only tools: `get_business_snapshot`, `get_metric` (optional `breakdown` = the metric's records query), `list_insights`, `get_client_health`, all built from `metrics.yaml` and `scope_pipeline` (no new metric math). Company and metric ids are schema enums; unknown arguments refused. Tests: values equal `snapshot.json`/`insights.json` for all three companies, invalid input rejected, no file changes, and the SDK client over real HTTP (2026-07-28 and legacy). `make mcp-local`. **Inspector check pending (owner)** |
| 8.1b | Next | `get_pipeline_risks`, `ask_data`, `list_pending_approvals`, `get_hours_saved`, `get_readiness_report` |
| 8.2–8.4 | Not started | Auth, public endpoint, connect page |

## Open questions for the owner

1. ~~Is the AWS account new?~~ Answered 2026-12-03: new, created 2026-12-03 with the new sign-up; now on the Paid plan.
2. Credit expiry: about 2026-12-03 + 12 months = **2027-12-03**. Review recurring costs in early November 2027.
3. Slack risk R1: confirm with Slack before the first paying client.
4. Before deploying `Scope`: the account's Lambda concurrency limit (Service Quotas). Scope reserves 10 (the agents function added 1), and AWS keeps 10 unreserved, so a limit of 10 must be raised first (free request).
5. A sign-in prefix for the client-style deployment (`authDomainPrefix` in `infra/config/client-demo.json`, unique across AWS) and, if wanted, an email for alarms.
6. ~~Phase 5 models and the hard stop~~ Answered 2026-12-03: **run the live test** (owner enables Nova Micro and Lite in `us-east-2`; one run per agent on demo data, paid from credits, estimated under $0.05), and **approve `AWS::Budgets::BudgetsAction`** for the deny-InvokeModel stop (layer 5).
7. ~~Phase 5 demo output~~ Answered 2026-12-03: **rules only, $0.** The public demo keeps the rule-based agent output.
8. ~~5.12 MCP client~~ Answered 2026-12-03: **build it with an empty allowlist.** It is tested against a fake server inside the tests and connects to nothing until a server is added to a client's config.

## Decisions this session

- 2026-12-03, builder (owner asked for two hours of unattended build): **Phase 5 ships with models off.** A deployment runs every agent on its rules until the owner sets `agents.modelProvider: "bedrock"` in its config; that one switch adds the IAM allowlist and the Bedrock budget. Lead watch and client watch are rules-only by design (a list of records needs no model). The deny-InvokeModel budget action (layer 5) is not built because its resource type is not approved yet.

- 2026-12-03, owner: **duckdb.org added as a styling influence** (brand guide 1d). First small changes: pill buttons, a soft yellow demo notice strip, dark text on the orange button.
- 2026-12-03, owner: **the bright yellow everywhere.** `#FFF100` (DuckDB's yellow, with its `#EDDD0C` edge so it reads on white) is the one yellow in the logo, the app icons, the demo notice strip and every yellow swatch. The app icons were still on the older softer yellow and warm-black tile; they are re-rendered from `favicon.svg` by `pnpm icons`.
- 2026-12-03, owner: **social card back to "In focus", updated.** The lens card returns with the newer insights (an "Also" row: forecast gap, weekly review, AI readiness) and the current styling (yellow Live demo pill, pill chips, yellow edge); a "Built with" stack-by-layer block replaces the test count and the budget, with the GitHub address on the left below it, at the owner's request (owner picked the layer layout from four options). Replaces "Bento" (brand guide §9).
- 2026-12-03, owner: **social card is "Bento".** Chosen from three concepts in the duckdb.org-influenced styling; replaces "In focus". Plain text on the left, four cards on the right (brand guide §9).
- 2026-12-03, owner: **no grid, no blue tint; Atlas greys.** The graph-paper background is gone and the cool slate neutrals are replaced by Atlas's greys (`--ink-3` slightly darker than Atlas's to pass AA). Added a moving "Works with what you already use" strip (runkiri.com influence) on Overview and Architecture: names only, with a line stating what works today versus planned. Social preview: "In focus" (a scope lens over CRM rows, with Atlas-style plain text and the repository address), chosen from three further concepts after the spec-sheet version.
- 2026-12-03, owner: **simpler colours.** Orange and blue are the main colours, yellow third, purple least (logo and AI agents only, never a status). At risk / behind pace moved from lilac to orange. No brown or olive ink: words are neutral and the colour sits in the shape beside them; only links are a deeper blue. Brand guide sections 2, 4 and 5 rewritten. Fonts checked against Atlas (`app/layout.tsx`, `globals.css`): Inter for text, Manrope 500–700 for headings with -0.015em tracking, Source Code Pro 400–500 for mono labels (500 weight, 0.7rem, 0.08em caps); Scope now matches, and the social card drops Manrope 800 and mono 600.
- 2026-12-03, owner: **only the four logo colours.** Orange `#FF9900`, blue `#5C95EE`, lilac `#D27FE3`, yellow `#FFF100`, plus slate neutrals; nothing else. Status: healthy blue, watch yellow, at risk lilac, needs-you orange (Draft B, chosen from three drafts), always with an icon and a word. React blue, Amplify pink, the warm yellow `#FFD940`, olive, and Atlas's green and red removed. Brand guide sections 2–5 rewritten; social preview re-rendered.
- 2026-12-02, owner: **self-sustaining on price.** AWS credits (about $100) may be used; out-of-pocket cash capped at **$25 per year**; steady state runs on always-free allowances and never needs paid scaling. Paid plan with budget alerts is fine. Two stages: use the credits on purpose in the first year; after they expire, free-cost tools only. Recorded in design sections 18 and 23, build plan 0.2, and AGENTS.md rule 1.
- 2026-12-02, owner approved the six-layer AI cost plan (design 9.5); build plan 5.1, 5.2, 5.11 updated.

- 2026-12-02, owner: brand and styling guide (`docs/brand-guide.md`): Atlas base, Amazon-orange brand, DuckDB-yellow backend, React-blue frontend, other colours from the AWS Amplify illustration, AWS-console-familiar layout.
- 2026-12-02, owner: plug-in points for MCP servers, connectors, and tools (design §7.1).
- 2026-12-02, owner: **Apple first.** Safari on iPhone, iPad and Mac is the main target; Chrome, Android and Firefox must also work. CI runs Playwright's WebKit on iPhone, iPad and Mac sizes. Playwright's WebKit is close to Safari but not identical: check on a real iPhone before calling the live site ready.
- 2026-12-02, owner: the app **follows the device's light or dark setting**, with a switch to pin either; the owner mostly uses light.
- 2026-12-02, owner: **nitro-ui.com as a styling influence** (warm paper and brown ink, mono labels, hatching, tick-mark dividers); **Atlas's fonts kept** (Inter, Manrope, Source Code Pro). Brand guide §1b.
- 2026-12-03, owner: **nitro-ui.com influence removed**: it clashed with the Atlas and AWS styling. Neutrals back to the Amplify palette, plain mono caps section labels, the forecast a soft tint instead of hatching; the social preview matches. Brand guide §1b.
- 2026-12-03, owner: **runkiri.com as a styling influence**, with Amplify colours as the accents and Atlas's fonts and foundations kept. The owner picked draft C of three: slate neutrals, faint grid, mono panel headers, boxed tags, joined metric tiles, Amplify pixel blocks beside card labels; Atlas's 12 px corners stay. Brand guide §1c.

## Verified facts log
- 2026-12-07: `mcp` 2.3.0 (MIT): `MCPServer.streamable_http_app(stateless_http=True, json_response=True)` answers 2026-07-28 requests and the legacy initialize handshake with no `Mcp-Session-Id` (protocol test). The SDK drops unknown tool arguments silently, so Scope adds a small middleware that refuses them. Tool signatures are read at runtime, so `scope_mcp/server.py` does not use `from __future__ import annotations`.
- 2026-12-04: Slack: `chat:write.customize` lets an app set `username` and `icon_emoji` per message; request signatures are `v0=` HMAC-SHA256 of `v0:{timestamp}:{body}` with the signing secret, and Slack advises refusing timestamps older than 5 minutes; apps must answer within 3 seconds (Slack docs via Context7).
- 2026-12-04: DuckDB `json_serialize_sql` refuses anything but SELECT ("Only SELECT statements can be serialized"), which makes it a sound first gate; DuckDB-Wasm 1.33.1 (DuckDB 1.5.4) does not bundle the JSON extension, so the guard cannot run in the browser.


See design section 24. Add new verifications here with the date.

- 2026-12-03: the accent colours checked against a screenshot of aws.amazon.com/amplify: lilac `#D27DE3`, blue `#5F95F0`, yellow `#FFDD42`, olive `#3B4400`, near-black `#13100B`, within a shade of the brand guide's values (section 3). Pink was not in the captured part of the page.
- 2026-12-02: Cognito Lite and Essentials both include 10,000 monthly active users free, with no end date; managed login is Essentials and up; the classic hosted UI is in every tier (AWS pricing page and Cognito developer guide).
- 2026-12-02: CloudFront origin access control for Lambda function URLs signs the origin request with its own `Authorization` header (CloudFront developer guide); Scope sends its token in `X-Scope-Token`.
- 2026-12-02: versions on PyPI: boto3 1.44.18, moto 5.2.6, PyJWT 2.15.1, cryptography 51.0.0; DynamoDB Local 2.6.1 (Maven Central).
- 2026-12-02: the pyarrow 26 + DuckDB 2.0.1 Lambda bundle for arm64 is 181 MB unzipped after removing Flight, headers and Cython sources (Lambda limit 250 MB). Removing Substrait breaks `import pyarrow`.

- 2026-12-02: Amazon Nova prices (US East) recorded in design 9.5; Region later moved to `us-east-2` (design §23, 2026-12-03); availability there still to verify.
- 2026-12-02: HubSpot and Pipedrive raw shapes in the seed generator are modelled on their public APIs from memory; check field-level fidelity against the live APIs in Phase 9 **(verify)**.
- 2026-12-02: AWS Free Tier FAQs and CloudFront flat-rate docs checked; findings in design 3.1. Free-plan accounts are suspended at 6 months and cannot use CloudFront flat-rate plans; Paid plan keeps always-free allowances indefinitely and offers a monthly spend limit (minimum $20) that pauses resources.
- 2026-12-02: DuckDB 2.0.1 on PyPI; the `x -> ...` lambda syntax is deprecated in 2.0.
- 2026-12-02: brand colours checked: DuckDB Lemon Yellow #FFF100 (duckdb.org design manual), React blues (react.dev colors.js), Amazon orange #FF9900; AWS Amplify page background #13100B and logo orange #FF6200.
- 2026-12-02: **DuckDB-Wasm 1.33.1-dev57.0 (DuckDB v1.5.4) bundles neither the Parquet nor the ICU extension**; it downloads them from extensions.duckdb.org at run time. Scope therefore ships browser marts as Arrow IPC (read by the core build) with plain UTC timestamps (no ICU needed), and turns extension downloads off. The lake keeps Parquet. Checked by running the engine in Node.
- 2026-12-02: tool versions checked on the registries: aws-cdk-lib 2.278.0, aws-cdk CLI 2.1149.0, TypeScript 6.0.3 (TS 7 exists but typescript-eslint supports <6.1), vitest 5.1.2, eslint 9.39, typescript-eslint 8.74, pytest 9.2, ruff 0.17, uv 0.11, pnpm 10.28, Node 22.

## Session notes
- 2026-12-07: Phase 8.1a (SLTY-42) built by Breacher: MCP server core with 4 read tools, `make mcp-local`, protocol test in `make check`. Open for 8.1b/Lambda: how the SDK's session-manager lifespan behaves behind a Lambda ASGI adapter. Nothing deployed, $0.
- 2026-12-04: Phase 7 (7.1–7.8) built in an unattended session: Slack adapter and manifest, signed receiver, SQS worker, personas, scheduled posts, mentions through the Analyst, approvals from Slack, chime-in, CDK, runbook, and a Slack screen in the demo drawn from the real worker's output. Finding: the demo copy script did not ship the new `slack.json`, caught by a screenshot, not by the tests (the unit tests use a fixture). Nothing installed or deployed, no model calls, $0.
- 2026-12-04: Phase 6 (6.1–6.4) built in an unattended session: approved views, SQL guard with 60 hostile cases, 23 reviewed questions, 20-question benchmark matched in Python and the browser, Analyst agent with a figure check, daily ask cap, Ask screen. Nothing deployed, no Bedrock calls, $0.

- 2026-12-03 (evening): Built the "How AI helps" screen (5.13) and a silent walkthrough video for small business owners (`docs/demo/`, recorded with Playwright from the local build by `apps/web/scripts/record-walkthrough.mjs`). README refreshed for visitors: live demo link, video, the three slides, Phase 5 review. Removed two lines of copy that still said agents "arrive in Phase 5".

- 2026-12-03 (later): **First live model calls** (5.1 smoke test, owner-approved). Findings, each fixed with a test: Nova writes its reasoning in `<thinking>` tags, so the runner strips them before anyone sees the text; Nova Micro proposes several actions in one reply and hit the 400-token limit, so the small tier's `max_tokens` is now 1000 (worst case about $0.00014 a call); Micro proposed 4 of 7 follow-ups and the code check added the rest, so the summary now says what the rules added. In AWS's current setup, Amazon's own models need no access request; a short-term Bedrock API key (12 hours at most) was enough.

- 2026-12-03: Phase 5.1–5.11 built in one unattended session: model tiers, budget, guarded model, definitions, runner, tool registry, approvals, four agents, hours saved, agents Lambda and schedules, API routes, Approvals and Agents screens, demo output. Nothing deployed, no Bedrock calls, $0. Findings: Strands wraps errors from later loop cycles in `EventLoopException`, so the runner searches the cause chain for a budget or step stop; DynamoDB condition expressions cannot add, so the budget stores `committed` and checks it against `limit - cost`; the agents Lambda bundle is 124 MB (Strands brings MCP, OpenTelemetry and Starlette).

- 2026-12-03: **Demo live** at https://d2xvb8ftrwrxk8.cloudfront.net, checked by the owner on an iPhone. Findings: the new AWS sign-up pins Regional resources to the project's Region (`us-east-2`), so Scope moved from `us-west-2`; IAM Identity Center would remove the spend limit, so setup runs in CloudShell; GitHub's OIDC subject carries numeric owner and repository IDs (`repo:owner@id/name@id:environment:demo`), so the deploy role trusts that form.

- 2026-12-02: Phase 3 code (3.1–3.10) built and tested locally: operational store, connector registry, sync, transform and metrics functions, API with token and role checks, CDK backend stack, Lambda bundles, sign-in, client build, Settings health. Nothing deployed; $0. Findings: CloudFront OAC and app tokens both want `Authorization`; a dependency loop between the API and the sign-in client (solved with a Parameter Store value); pyarrow's core needs Substrait.

- 2026-12-02: Planning session. Design, build plan, mentorship track, and handoff file written. No code yet.
- 2026-12-02: Phase 1 tasks 1.1 and 1.2 built locally on branch `phase-1-local`; pushed as a new PR once PR #13 merges (this session may push to one branch only). Finding: planting the quiet client on randomly occurring clients failed for some seeds; fixed by creating dedicated long-standing clients for it, and a seed-and-date sweep was added to the tests.
- 2026-12-02: Phase 2 tasks 2.1–2.4 and 2.7 built and tested locally (unit, component, DuckDB-Wasm parity, Playwright on Chromium desktop and Android sizes). The live site needs owner tasks 0.1 and 0.2, then 2.5 and 2.6.
- 2026-12-02: Phase 0 code tasks (0.3, 0.4 synth, 0.5, 0.7). No AWS calls made. The cloud build container has AWS access-key variables of unknown origin; the Makefile strips them so local checks cannot touch an account. Do not use them.
- 2026-12-08: README architecture picture (owner asked; chose the tinted look). Archify 3.3.5 checked 22 code references at `47d33c4`, laid it out and passed every gate; `docs/architecture/diagram/` holds the spec, the restyle and font-subset scripts, and how to rebuild. Light and dark SVGs (154 KB each) in `docs/images/`. Builder-only tools, nothing in CI; $0.
