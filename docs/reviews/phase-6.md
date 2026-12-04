# Phase 6 review: Ask-your-data (on the demo, Analyst not deployed)

**Dates:** 2026-12-04 · **Pull request:** see the Phase 6 pull request linked from [STATUS](../STATUS.md)

## What was built

An **Ask** screen where anyone can ask about deals, leads and clients in plain words. Every answer shows the number, the period it covers, and the query behind it ("How this was calculated").

- **Reviewed questions first.** 23 questions that a person has checked ("How much have we won this quarter?", "Which clients are at risk?", "How fast do we reply to new leads?") are matched by keywords and answered by reviewed SQL. No AI, no cost, and in the demo they run in the browser.
- **Approved views.** Seven views (`ask_deals`, `ask_leads`, `ask_clients`, `ask_period`, `ask_monthly`, `ask_weekly`, `ask_stages`) are the only things a question can read. Their description is generated from `metrics.yaml` ([ask-views.md](../architecture/ask-views.md)).
- **SQL guard.** Before any written SQL runs, DuckDB parses it into a syntax tree and the guard walks every node: one SELECT, approved views only, allowlisted functions only. Then it runs in a sealed in-memory database with no file or network access, a 200-row limit and a 5-second timeout.
- **Analyst agent.** For other questions, when a deployment turns models on, the Analyst writes its own query through the guard. Its answer is refused unless that query really ran and the figure is in its result.
- **Daily cap.** A deployment-wide limit on model questions per day, one conditional database write per question. When it is reached, people get the worked examples instead. The public demo's cap is zero: rules only.

```mermaid
flowchart LR
  Q[Question] --> M{Reviewed<br/>question?}
  M -->|yes| R[Reviewed SQL<br/>no AI, $0] --> A[Figure · period · query]
  M -->|no| OFF{Models on and<br/>cap has room?}
  OFF -->|no| EX[Worked examples]
  OFF -->|yes| AN[Analyst] -->|run_query| G[SQL guard<br/>parse tree, views only] --> DB[(Sealed DuckDB<br/>row limit, timeout)]
  DB --> AN --> C{Figure in a<br/>query that ran?}
  C -->|yes| A
  C -->|no| EX
```

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 6.1 Views and schema doc | Views documented automatically | `test_every_view_runs_and_returns_its_documented_columns`, `test_views_doc_is_generated_from_metrics_yaml`, `test_the_browser_file_is_generated_and_current` (`services/pipeline/tests/test_ask.py`) |
| 6.2 SQL guard | A suite of hostile inputs is all rejected | `data/ask/hostile.json`: 60 cases (writes, files, extensions, settings, table functions, schema names, clock, recursive bombs, two statements…) refused and never run; 9 good queries pass; `test_a_slow_query_is_stopped`, `test_rows_are_capped`, `test_the_box_has_no_external_access_even_if_the_guard_missed` |
| 6.3 Analyst and Ask screen | 20 benchmark questions answered correctly on seeded data | `test_benchmark_answers_are_correct_for_every_company` for all three companies (each checked against a metric or independent SQL); the browser's answers equal Python's (`duckdb.node.test.ts`); `test_analyst.py` (invented figure refused, SQL that never ran refused, hostile model SQL never runs); `App.test.tsx` "Phase 6" tests |
| 6.4 Demo daily cap | Cap enforced in a test | `test_the_daily_cap_is_enforced`, `test_a_zero_cap_never_calls_the_model`, `test_capped_questions_get_worked_examples_not_the_model`, `test_reviewed_questions_do_not_use_the_cap` |

All checks run in `make check`: 501 Python, 76 web and 36 infrastructure tests, plus the DuckDB-Wasm node tests. No test calls Bedrock.

## What was verified

- DuckDB's `json_serialize_sql` refuses anything that is not a SELECT, so parsing is itself the first gate (2026-12-04).
- DuckDB-Wasm 1.33.1 (DuckDB 1.5.4) does not include the JSON extension, and Scope keeps extension downloads off, so the guard cannot run in the browser (2026-12-04).

## What surprised us

- **The guard cannot run in the browser.** The design pictured the same guard everywhere. Instead, the browser runs only reviewed SQL that ships with the app, and CI passes every rule through the server guard ([decision log](../superpowers/specs/2026-12-02-scope-design.md#23-decision-log)).
- **YAML read `no` as false** in a keyword list. It is quoted now.
- **One demo company records no lead source.** The "where do leads come from" answer now says "not recorded" instead of dropping those leads.
- **Keyword matching needed tuning** for five benchmark questions ("still waiting for a reply" versus "waiting leads"). The benchmark caught each one.

## Cost

$0. The demo answers from rules in the browser. With models on, a question costs one small-model run (Nova Micro, about $0.0005), and the daily cap and the monthly Bedrock budget both bound it.

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **`/api/ask` for a client deployment** is the next deployment task: the Analyst, guard and cap are built and tested, but no route calls them yet. The cap per day is the owner's choice.
- The reviewed questions are the cheapest path and the most trusted one. Each question the Analyst answers well in a deployment is a candidate for a new reviewed rule.
- Phase 7 (Slack) can reuse Ask directly: a Slack question goes through the same rules, guard and checks.

## Next

Phase 7, Slack. Read risk R1 (Slack's rate limits for apps outside the Marketplace) before building, and don't call `conversations.history` or `conversations.replies`.
