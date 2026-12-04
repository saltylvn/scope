# Phase 5 review: Agents, approvals and hours saved (demo live, backend not deployed)

**Dates:** 2026-12-03 · **Pull requests:** [saltylvn/scope#18](https://github.com/saltylvn/scope/pull/18) (5.1–5.12), [saltylvn/scope#19](https://github.com/saltylvn/scope/pull/19) (5.13, the "How AI helps" screen and client demo kit)

## What was built

Four agents that read the business's numbers on a schedule and draft the follow-up, with a person approving every change:

- **Pipeline hygiene** drafts a follow-up for each stale or past-due deal. An AI model writes the drafts; code then checks them and adds any deal the model missed.
- **Weekly briefing** writes the Monday review as a short summary. Every number it writes must appear in the review, or the plain review is shown instead.
- **Lead watch** and **client watch** run on rules only, at no model cost. They flag leads waiting past the response target and clients who have gone quiet.
- **Approvals.** Every proposed change waits with its reason. A lead or the owner approves or rejects it, and who decided, and when, is recorded. Nothing reaches the CRM without approval.
- **Hours saved.** Minutes per approved item, per agent, as plain sums that anyone can check.
- **Agent library.** Each agent's schedule, autonomy, latest run and time saved. The owner switches agents on or off.
- **Outside tools through MCP.** A client's own MCP servers can give agents more tools, but only hosts on the deployment's allowlist (empty by default). Only the tools the client names are exposed. Write tools become proposals and are never called, and anything a server returns is passed to the model as untrusted data.
- **How AI helps.** A screen for client meetings with three pictures (the agent loop, how Scope connects, today's live feed), each saveable as a slide. See the [client demo kit](../demo/README.md).

```mermaid
flowchart LR
  SCHED[EventBridge schedule] --> RUN[Shared runner<br/>Strands loop]
  RUN -->|tools| REG[Tool registry<br/>metrics · records · review]
  RUN -->|allowlisted| MCP[Outside MCP tools<br/>reads quoted, writes proposed]
  RUN -->|guarded| BR[Bedrock Nova<br/>budget + step limit]
  RUN --> CHECK[Code check<br/>rules fill gaps]
  CHECK --> PROP[(Proposed actions)]
  PROP --> APP[Approvals screen] -->|approved| EXEC[execute_write]
  APP --> HRS[Hours saved]
```

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 5.1 Model tiers | Only approved models can be called; IAM matches | `approved_models.json`, `test_models.py`; CDK grants `InvokeModel` on those ARNs only (`scope-stack.test.ts`). Live smoke test passed 2026-12-03 |
| 5.2 Token budget | A call that would cross the monthly limit is never made | `test_budget.py` (worst case reserved with one conditional write); `test_budget_used_up_falls_back_to_rules_with_no_model_call`; Budgets action denies `InvokeModel` at 100% |
| 5.3–5.4 Runner and tools | A new agent comes from a YAML file alone; bad tool input returns the valid choices | `test_a_definition_file_alone_adds_an_agent`, `test_definitions_reject_unsafe_combinations`, `test_tools_return_how_to_fix_bad_input` |
| 5.5 Approvals | Two people cannot both decide; nothing executes unapproved | `test_a_decision_is_final`, `test_execute_write_rejects_unapproved_actions` (`test_actions.py`); `App.test.tsx` "approving moves an action to Decided" |
| 5.6–5.8 Agents | Planted stale deals, slow leads and quiet clients are all flagged | `test_hygiene_rules_propose_a_follow_up_for_every_planted_deal`, `test_hygiene_model_run_is_checked_and_gaps_filled`, `test_lead_watch_flags_planted_waiting_leads`, `test_client_watch_flags_planted_clients` |
| 5.7 Briefing | An invented number sends the plain review instead | `test_a_narrative_with_an_invented_number_is_replaced` |
| 5.9–5.10 Library, hours saved | Switched-off agents do nothing; totals equal the sum | `test_turning_an_agent_off_stops_its_next_run`, `test_totals_equal_the_sum_of_counted_actions`, `test_agents_catalogue_switches_and_hours_saved`; `App.test.tsx` switch tests |
| 5.12 MCP client | A write never reaches the server; a refused host is never contacted | `test_outside_tools.py`, with a real MCP server in memory |
| 5.13 How AI helps | Three visuals from real data, each saveable | `AiVisuals.test.ts`, `App.test.tsx`; Save all checked in Chromium |

All checks run in `make check`: 323 Python, 73 web and 36 infrastructure tests. No test calls Bedrock; recorded model replies drive the agent tests.

## What was verified

- Amazon's own Bedrock models need no access request in the current console, and a short-term Bedrock API key (12 hours at most) was enough for the smoke test (2026-12-03).
- AWS Budgets actions are free for the first two per account, and AWS does not reverse an action itself: the owner removes the deny policy after the month resets (2026-12-03).

## What surprised us

- **Nova writes its reasoning in `<thinking>` tags.** The runner strips them before anyone sees the text.
- **The small model ran out of tokens.** Nova Micro proposes several actions in one reply and hit a 400-token limit. The limit is now 1,000, which is still about $0.00014 a call at worst.
- **The model missed deals; the code check caught them.** Micro proposed 4 of 7 follow-ups and the rules added the other 3. The run summary now says what the rules added.
- **Strands wraps errors from later loop cycles.** The runner follows the cause chain to find the real reason a run stopped.

## Cost

About $0.0015 of credits for the five live smoke-test runs. The public demo runs on rules only, with no model calls (owner decision 2026-12-03). With models on, a monthly Bedrock budget stops calls before the limit, and the budget action denies model calls at 100%.

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **Executing an approved outside write** (through a client's MCP server) is not built; no client needs it yet.
- **Readiness gates** should stop an agent from being switched on while the readiness check marks it "Not yet".
- **The agents Lambda bundle is 124 MB** (Strands brings MCP and OpenTelemetry). Watch it against the 250 MB limit.

## Next

Phase 6, ask-your-data: questions in plain English, answered from the same metric definitions, with the SQL shown.
