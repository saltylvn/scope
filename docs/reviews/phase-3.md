# Phase 3 review: Backend core (code complete, not yet deployed)

**Dates:** 2026-12-02 → 2026-12-02 · **Pull requests:** [saltylvn/scope#13](https://github.com/saltylvn/scope/pull/13) (Phases 0–3 together, because this build session could push to one branch only)

## What was built

The backend for one client: a data lake, an operational table, a nightly pipeline, sign-in, an API, and the same React app in a signed-in build. All of it is tested locally and in CI. **None of it is deployed:** deploying needs the owner's AWS account (tasks 0.1, 0.2, 0.4). The steps and the remaining checks are in [`docs/runbooks/backend.md`](../runbooks/backend.md).

```mermaid
flowchart LR
  SCH[Scheduler<br/>nightly] --> SF[Step Functions]
  SF --> SYNC[sync] --> RAW[(S3 raw/)]
  SF --> TX[transform<br/>DuckDB] --> MARTS[(S3 curated/, marts/)]
  SF --> MET[metrics] --> APP[(S3 app/)]
  SF --> NOTE[notify] --> SNS[SNS email]
  SYNC & TX & MET & NOTE --> DDB[(DynamoDB<br/>health, cursors, goals)]
  USER[Browser] --> CF[CloudFront] --> SITE[(S3 app site)]
  CF -->|/api/*, origin access control| API[API function] --> DDB
  API -->|5-minute links| MARTS
  USER --> COG[Cognito sign-in]
```

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 3.1 Data bucket | Objects expire in a test prefix | **Code only.** CDK test: private bucket, `raw/` expires after 90 days. Check expiry after deploy |
| 3.2 DynamoDB | Access-pattern tests pass against DynamoDB Local | `services/common/tests/test_store.py` on DynamoDB Local in CI (moto locally) |
| 3.3 Transform | Builds marts from seeded raw files in S3 | `services/pipeline/tests/test_lambdas.py` (fake S3); `make lambda-smoke` runs the trimmed bundle alone in CI |
| 3.4 Sync | Raw files land with correct partitions | Same file: partitions, every record unchanged, resume after a cut-off, no duplicates |
| 3.5 Workflow | One execution succeeds | **Code only.** A full sync → transform → metrics → notify run gives exactly the demo's numbers (test). One real execution after deploy |
| 3.6 Cognito | Sign-in works; role claim present | **Code only.** PKCE tests in `apps/web/src/data/auth.test.ts`; the API reads the role from `cognito:groups` (tests). Real sign-in after deploy |
| 3.7 API | Unauthenticated call returns 401; member cannot reach owner routes | `services/api/tests/test_api.py` |
| 3.8 Client DataSource, Settings | Signed-in user sees the same dashboards from the deployed lake | `apps/web/src/data/api.test.ts`, Settings tests in `App.test.tsx`, e2e on every company. The deployed check waits for deploy |
| 3.9 Guardrails | CDK assertions test these on all functions | `infra/test/scope-stack.test.ts` |
| 3.10 Connector registry | Adding a connector is one entry; unknown or disabled fails validation | `services/connectors/tests/test_registry.py`, `test_deploy_configs.py` |

## What was verified

- Cognito Lite and Essentials both include 10,000 free monthly active users with no end date. The classic hosted sign-in page works in every tier (AWS pricing page and developer guide, 2026-12-02).
- CloudFront's origin access control for a function URL signs each request with its own `Authorization` header (CloudFront developer guide, 2026-12-02).
- The arm64 pipeline bundle (DuckDB 2.0.1, pyarrow 26) is 181 MB unzipped, inside Lambda's 250 MB limit.

## What surprised us

- **Two things wanted the `Authorization` header.** With origin access control, CloudFront signs the request to the API itself. The app's sign-in token therefore travels in `X-Scope-Token`, and only CloudFront can call the function URL.
- **A dependency loop in the stack.** The API needed the sign-in client's id, the client needed the app's address, and the app's address (CloudFront) needed the API. The client id now sits in a Parameter Store value that the API reads when it starts.
- **pyarrow's core loads Substrait.** Removing it to save space broke `import pyarrow`. The smoke test, which runs the bundle with nothing else on the path, caught it before any deploy would have.
- **DuckDB's S3 extension would be another run-time download,** the same problem as Phase 2's browser finding. Functions copy the few MB they need to `/tmp` instead.
- **A new AWS account may allow only 10 concurrent Lambda executions.** Scope reserves 9 as its cost shield, and AWS keeps 10 unreserved, so such an account must ask for more before the first deploy. The request is free.

## Design changes

Recorded in [design §23](../superpowers/specs/2026-12-02-scope-design.md#23-decision-log) (2026-12-02, builder): no `httpfs`, full daily snapshots for sync v1, `X-Scope-Token`, classic hosted sign-in, groups as roles, the Parameter Store client id, any-origin GET on pre-signed links, one config file per deployment, arm64, and plain JSON logs until Phase 5. Build plan 3.3 was reworded.

## Cost

$0. Nothing was deployed. Once deployed, every resource fits an always-free allowance at one client's volume, except S3 storage, which costs cents (runbook table).

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **Owner, before deploy:** the concurrency quota, a unique sign-in prefix, and optionally an alarm email (STATUS questions 4 and 5).
- **Goals (4.1)** already flow from the table into pace: a stored goal replaces the demo goal (test). Phase 4 adds the Settings form and a write route on the API, which will be the API's first non-GET method. CloudFront origin access control then needs the request body's hash from the browser.
- **Sync v1 copies everything every night.** That is fine for seeded data and small CRMs. Phase 9 adds incremental pulls from the same cursor.
- **Six of the ten free alarms are used.** Phase 5's agent and queue functions must share alarms, or use one composite "any function failed" alarm.
- **Risks moved:** R7 now also covers Lambda (no DuckDB extensions anywhere). New watch item: the 250 MB bundle limit. Today's margin is about 70 MB; a future DuckDB or pyarrow release could use it up.

## Next

Phase 4, insights complete, built locally on the demo while the owner's account is set up.
