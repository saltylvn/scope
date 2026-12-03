# The operational table (build plan 3.2, design §6.4)

One DynamoDB table holds everything that is not analytics: settings, people and roles, connector settings, sync cursors, goals, pipeline health, the audit log, insight cards, weekly reviews, the readiness report, and (from Phase 5) proposed actions and the model-spend counter.

**Capacity:** provisioned at a fixed 10 read and 10 write units, plus one index at 5/5, with no auto scaling. The account's always-free allowance is 25/25 in total, which leaves 10/10 for a scratch deployment. Keys and capacity are in [`table_schema.json`](../../services/common/scope_common/table_schema.json), read by both the CDK stack and the Python store, so the two cannot drift.

## Keys

| `pk` | `sk` | Item | Read by |
|---|---|---|---|
| `ORG#<org>` | `SETTINGS` | Org settings | App, agents |
| `ORG#<org>` | `USER#<sub>` | A person and their role | Settings (owner) |
| `ORG#<org>` | `CONNECTOR#<name>` | A configured connector | Settings, sync |
| `ORG#<org>` | `CURSOR#<connector>#<object>` | Where the last sync stopped (resumable) | Sync |
| `ORG#<org>` | `GOAL#<period>#<metric>` | A target the owner set | Transform |
| `ORG#<org>` | `HEALTH#<component>` | Latest run of each pipeline step | Settings → System health |
| `ORG#<org>#RUNS#<yyyy-mm>` | `<iso time>#<component>` | Run history | Settings |
| `ORG#<org>#AUDIT#<yyyy-mm>` | `<iso time>#<id>` | Audit log, append-only | Owner, reviews |
| `ORG#<org>` | `INSIGHTS` | The latest insight cards, replaced each run (4.5) | Overview, API, Phase 5 agents |
| `ORG#<org>` | `REVIEW#<week start>` | One weekly business review (4.7); the Phase 5 narrative updates the same item | Weekly review |
| `ORG#<org>` | `READINESS` | The latest AI readiness report (4.6) | Readiness, Phase 8 MCP tool |
| `ORG#<org>` | `ACTION#<id>` | A proposed action (Phase 5) | Approval queue |

**Index `gsi1`:** `gsi1pk = ORG#<org>#ACTIONS#<status>`, `gsi1sk = <created time>`. It serves one question: "pending actions, oldest first".

**Time to live:** `expires_at`, for Slack thread context (Phase 7).

## Why this shape

- **One Query per screen:** everything Settings needs sits under `ORG#<org>`, read with `begins_with` on the sort key.
- **Bounded partitions:** run history and the audit log are split by month, so no item collection grows without limit.
- **One index, used for one queue:** a second index would have to share the 25/25 allowance.
- **`org_id` in every key:** a later multi-tenant option (design §4.1, approach C) needs no data migration.

Tests: `services/common/tests/test_store.py`. They run against moto locally and against DynamoDB Local in CI.
