# Phase 4 review: Insights complete (built on the demo, not yet deployed)

**Dates:** 2026-12-02 → 2026-12-03 · **Pull requests:** [saltylvn/scope#13](https://github.com/saltylvn/scope/pull/13) (Phases 0–4 together, because this build session could push to one branch only)

## What was built

All four insights and the AI readiness check, built and tested on the three demo companies:

- **Forecast and goal pacing.** Pipeline shows what has been won, what the open deals are likely to bring, the goal, and the gap. It also lists the deals that would close the gap, biggest upside first.
- **Speed-to-lead in business hours.** A lead that arrives on Friday evening and hears back at 9:10 on Monday took 10 minutes, not 63 hours. Each company works in its own time zone and working hours.
- **Client health with reasons.** Each client is green, yellow or red, and every flag says why.
- **Weekly review.** A new screen compares last week with the week before and with the 8-week average, and lists the measures that moved most.
- **Insight cards on Overview.** The pipeline writes one card per insight: the number, the trend, and a suggested next step that names the deal, lead or client to start with.
- **Goals in Settings.** A lead or the owner saves this quarter's revenue goal, and pace and the gap change at once, with no rebuild.
- **AI readiness.** A new screen scores five areas of data quality from 0 to 100. It says what holds each area down, lists the three fixes that matter most, and shows which agents are safe to switch on.

```mermaid
flowchart LR
  CUR[(curated tables)] --> MARTS[marts SQL<br/>leads · weekly · readiness]
  MARTS --> MET[metrics.yaml]
  MET --> SNAP[snapshot.json]
  MARTS --> REV[review.py] --> RJ[(reviews)]
  MET & REV --> INS[insights.py] --> IJ[(insight cards)]
  MARTS --> RDY[readiness.py] --> RD[(readiness report)]
  RJ & IJ & RD --> DDB[(DynamoDB + app/*.json)]
  GOAL[Settings: goal] -->|browser swaps the goals table| DUCK[DuckDB-Wasm] --> PACE[pace and gap]
```

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 4.1 Goals | Changing a goal changes the gauge | `App.test.tsx` "saving a goal moves pace and the gap without a rebuild"; `duckdb.node.test.ts` reruns pace and the gap with the catalogue's own SQL in DuckDB-Wasm; `api.test.ts` checks the PUT and its body hash; `test_api.py` checks roles, validation and the audit entry |
| 4.2 Forecast and gap | Matches hand calculation on seeded data | `test_metrics_match_hand_calculation` (includes `forecast_upside`), `test_gap_view_lists_deals_until_the_gap_is_covered` |
| 4.3 Speed-to-lead | Planted slow leads appear in the waiting list | `test_planted_slow_leads_stay_slow_in_business_hours`, `test_business_minutes_skip_nights_and_weekends`, `test_stored_settings_change_the_lead_target` |
| 4.4 Client health | The planted quiet client is red with the right reasons | `test_marts_flag_the_planted_problems`, `test_client_health_explains_every_flag`; the client-health card names the quiet client (`test_insights.py`) |
| 4.5 Insight cards | Cards appear after a pipeline run | `test_full_run_matches_the_demo_build`: a full run stores the cards in the table and in `app/insights.json` |
| 4.6 AI readiness | Each seeded company gets a different, explainable score | `test_readiness.py`: Lumen & Lark 93, Ridgeline 81, Cedar & Pine 78. Every area score is the average of its checks, and every check's points follow from its counts |
| 4.7 Weekly review | Review lists the top changes week over week | `test_review.py`; `App.test.tsx` "the weekly review lists the top changes and switches weeks" |

All checks run in `make check`: 250 Python, 63 web and 29 infrastructure tests. End-to-end tests cover every screen for every company in Chromium and Firefox here, and in WebKit (Safari) in CI. `make lambda-smoke` builds all 39 marts from the trimmed Lambda bundle alone.

## What was verified

- CloudFront origin access control in front of a Lambda function URL needs the client to send the SHA-256 of a PUT or POST body in `x-amz-content-sha256` (CloudFront developer guide, checked 2026-12-03).
- DuckDB's `timezone()` needs the ICU extension. The Python package includes it. DuckDB-Wasm in the browser does not, and loading it would be a run-time download, so business minutes are computed in the pipeline.
- The pipeline bundle with time-zone data is 200 MB unzipped. Lambda's limit is 250 MB.

## What surprised us

- **A Phase 3 bug that only a write could show.** The site sent every 403 and 404 to the app's page, for deep links. That also hid the API's own 403s and 404s. Now S3 answers 404 for a missing page, because CloudFront may list the bucket. Only 404 goes to the app, and the API answers 503 when there is no data yet.
- **The first write route needed the body's hash from the browser.** The browser computes it with `crypto.subtle`, and the API checks it again.
- **Plain table names mean different things in different places.** In the pipeline, `deals` is the curated table; in the browser it is the mart. The weekly mart names `marts.deals` to make sure it reads the mart.
- **Readiness percentages were too close together.** At 95%, 92% and 90%, three companies looked the same. Scoring each check from 60% (0 points) to 98% (100 points) matches how agents behave: they learn from every record, so 85% complete is not 85% ready.
- **Planting messy data without breaking the other insights.** Problems go only on records older than 180 days, and the planting step runs last. Every existing test passed unchanged.

## Design changes

Recorded in [design §23](../superpowers/specs/2026-12-02-scope-design.md#23-decision-log) (2026-12-03, builder), with an "as built" note in §8:

- Business minutes are computed in the pipeline.
- Org settings form one validated model.
- A saved goal reruns only the metrics that use goals, in the browser.
- Writes carry a body hash.
- CloudFront turns only 404s into the app, and the API answers 503 when it has no data.
- The weekly review is rule-based, and the readiness check is scored in SQL.
- Seed problems are planted only on old records.
- Owner changes wait for Phase 9, because the model keeps only the current owner.

## Cost

$0. Nothing was deployed. When deployed, Phase 4 adds a few small DynamoDB items per night, inside the free allowance. It adds no new AWS resource types.

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **Phase 5 agents read the cards, reviews and readiness report** from the table. The briefing agent fills each review's `narrative` field, and every sentence it writes must point back to a number in the review.
- **The readiness gates become real:** the agent library (5.x) should refuse to switch on an agent that the latest report marks "Not yet", unless the owner overrides it.
- **Bundle headroom is now 50 MB.** It was 70 MB. Watch DuckDB and pyarrow upgrades.
- **Owner history for client health** waits for incremental sync (Phase 9).
- **Settings for the lead target** can be changed through the API by the owner. The app shows them read-only for now; an owner form is a small follow-up when a client asks.

## Next

Phase 5, agents and approvals. Its first task (5.1) needs the owner to enable model access in Bedrock, so it waits for the AWS account (tasks 0.1, 0.2, 0.4).
