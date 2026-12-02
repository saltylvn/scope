# Phase 1 review — Seeded data and the common model

**Dates:** 2026-12-02 → 2026-12-02 · **Pull requests:** [saltylvn/scope#13](https://github.com/saltylvn/scope/pull/13) (Phase 0 and Phase 1 together, because this build session could push to one branch only)

## What was built

Three invented companies with realistic CRM data, mapped onto one common model, and every headline number computed locally with DuckDB. `make demo-data` builds all three companies' marts in about a second; each mart file is tens of kilobytes, far under the 5 MB limit. No AWS was used.

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 1.1 Common model | Schema tests pass | `services/common/tests/test_model.py` |
| 1.2 Seed generator | Same seed gives identical output; each planted problem present | `data/seed/tests/test_seed.py`, including a sweep across seeds and dates |
| 1.3 Connector interface | Contract tests pass against the fixture | `services/connectors/tests/test_fixture_connector.py` |
| 1.4 Mapping | Row counts and spot values match ground truth | `services/connectors/tests/test_mapping.py` |
| 1.5 Transforms | Marts build in under 30 seconds; each under 5 MB | `services/pipeline/tests/test_pipeline.py` (`demo` fixture times the build; `test_every_mart_is_under_5_mb`) |
| 1.6 Metrics | Each metric tested against hand-calculated values | `test_metrics_match_hand_calculation`: ten metrics recomputed in plain Python from the common-model rows |

## What was verified

- DuckDB 2.0.1 is current on PyPI (2026-12-02). Its old lambda syntax (`x -> ...`) is deprecated; the marts use `lambda x: ...`.
- `date_diff('minute', ...)` counts minute boundaries crossed rather than elapsed minutes; response times use elapsed seconds instead.

## What surprised us

- **No wins this quarter.** The first marts showed almost no deals closed in the last three months, because the generator only closed deals older than 100 days. A demo whose pace gauge reads zero tells the wrong story, so recent deals now close too.
- **Closed deals look different in each CRM.** HubSpot records "closed won" as a stage; Pipedrive records it as a status and keeps the last open stage. The mapping normalises both to `closed_won` / `closed_lost` with a closing history entry, so stage win rates are computed the same way for every CRM.
- **Name clashes.** Marts such as `deals` share names with curated tables. Marts live in their own `marts` schema, and the metrics run on a connection that sees only the marts, which is also what the browser sees.

## Cost

$0. Everything ran locally.

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **Metric references are expanded before they reach the browser** (`dist/demo/metrics.json`), so the web app needs no template engine and runs exactly the SQL the tests check.
- **The demo goal is set relative to where the quarter is heading** (about 15% above), so the pace gauge always tells a story. Real goals come from Settings in task 4.1.
- **Speed-to-lead uses wall-clock minutes** with a 60-minute target. Business hours and a configurable target arrive in task 4.3; the mart has the columns needed.
- **Client health has no "owner changed" reason yet:** the common model keeps no owner history. Revisit in Phase 4.
- **Risks moved:** R7 (DuckDB-Wasm remote reads) is smaller: marts are tiny, so whole-file download is cheap.

## Next

Phase 2: the React app over these marts (build plan 2.1–2.4 and 2.7 locally; 2.5 and 2.6 need the owner's AWS account).
