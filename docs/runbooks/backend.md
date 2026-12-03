# Runbook: the backend for one client (Phase 3)

The `Scope` stack is one client's Scope: the data lake, the operational table, the nightly pipeline, sign-in, the API, and the app. `infra/config/client-demo.json` is a private deployment on seeded data, used to prove Phase 3 before any real CRM is connected.

**Nothing here has been deployed yet.** Each step that touches AWS is the owner's call (AGENTS.md rule 1).

## Cost

Every resource is on `infra/approved-services.json`, and CI checks the template. At one small client's volume, all of it fits inside always-free allowances (design §18):

| Resource | What Scope uses | Free allowance |
|---|---|---|
| Lambda | 5 functions, ~1–2 GB-minutes a night | 400,000 GB-seconds, 1M requests a month |
| Step Functions (Standard) | ~6 transitions a run, ~180 a month | 4,000 transitions a month |
| EventBridge Scheduler | 1 run a night | 14M invocations a month |
| DynamoDB | 1 table, 10 RCU / 10 WCU, plus 1 index at 5/5 | 25 RCU, 25 WCU, 25 GB |
| Cognito (Essentials) | a handful of people | 10,000 monthly active users, no end date (checked 2026-12-02) |
| CloudWatch | 6 alarms, logs kept 14 days | 10 alarms, 5 GB of logs |
| S3 | a few MB | Not always free: cents a month |
| Parameter Store | 1 standard parameter | Free |
| CloudFront | the app and `/api/*` | 1 TB and 10M requests a month |

## Before the first deploy

1. Owner tasks 0.1 and 0.2 (account, MFA, budgets) and 0.4 (`cdk bootstrap`).
2. **Check the account's Lambda concurrency limit.** Scope reserves 9 concurrent executions (the cost blast shield), and AWS requires 10 to stay unreserved. New accounts sometimes start at a limit of 10, and then the deploy fails. In the console: Service Quotas → AWS Lambda → *Concurrent executions*. If it is below 100, request 1,000. The increase is free. *Mentorship track 3.*
3. Choose a unique sign-in prefix: `authDomainPrefix` in the config becomes `<prefix>.auth.us-east-2.amazoncognito.com`, which must be unique across AWS.
4. Optional: add `"alarmEmail": "you@example.com"` to the config for alarm and nightly-run emails. Confirm the subscription email when it arrives.
5. Set `timeZone` in the config to the company's time zone (an IANA name such as `America/Chicago`). Speed-to-lead counts business hours in it, and the weekly review uses its weeks. The owner can change it later in Settings; a change applies at the next nightly run.

## Deploy

```bash
make lambdas
```

```bash
cd infra && pnpm cdk deploy Scope -c deployment=client-demo
```

`make lambdas` builds the arm64 bundles into `dist/lambda/`. The pipeline bundle is ~200 MB unzipped (it carries time-zone data since Phase 4), inside Lambda's 250 MB. A deploy without the bundles fails on purpose, so a placeholder is never deployed.

Then build the app and upload it:

```bash
make web-client
```

```bash
infra/scripts/upload-site.sh Scope apps/web/dist-client
```

## Add the first person

Self sign-up is off: people are invited.

```bash
aws cognito-idp admin-create-user --user-pool-id <UserPoolId output> --username you@example.com --user-attributes Name=email,Value=you@example.com Name=email_verified,Value=true
```

```bash
aws cognito-idp admin-add-user-to-group --user-pool-id <UserPoolId output> --username you@example.com --group-name owner
```

Cognito emails a temporary password. Groups are the roles: `owner`, `lead`, `member`.

## Acceptance checks after deploy

| Task | Check |
|---|---|
| 3.1 | Put a test object under `raw/test/`. Its expiry date (S3 console → object → *Expiration*) is 90 days out |
| 3.3 / 3.4 / 3.5 | Start the `Nightly` workflow with `{"today": "2026-12-02"}`. Every step succeeds. `raw/<source>/<object>/dt=.../part-*.json.gz` and `marts/` exist. Record the transitions per run (execution → *Events*) in STATUS |
| 3.6 | Sign in at the `SiteUrl` output. The access token has `cognito:groups` |
| 3.7 | `curl -i <SiteUrl>/api/me` returns 401. As a `member`, `/api/health` and `/api/admin/users` return 403. The function URL called directly (not through CloudFront) returns 403 |
| 3.8 | The dashboards show the same numbers as the public demo for Lumen & Lark Creative. Settings shows each step as working |
| 3.9 | Covered by `infra/test/scope-stack.test.ts`. Also check one alarm in the console |
| 4.1 | As a `lead`, save a goal in Settings: Pipeline shows the new gap at once, and the audit log has a `goal.set` entry. As a `member`, the goal is read-only. `curl -X PUT <SiteUrl>/api/goals` with a body but no `x-amz-content-sha256` is refused |
| 4.5 / 4.6 / 4.7 | After a nightly run, `/api/insights`, `/api/reviews` and `/api/readiness` answer 200 (503 before the first run). Overview, Weekly review and Readiness match the public demo for the same company |

**What the API answers:** 401 without a valid sign-in, 403 for a role that may not use the route, 400 for a write that is too large, altered, or not valid (the reason names the field, never the value), and 503 when the pipeline has not run yet. CloudFront turns only a 404 into the app's page, so every other status reaches the app unchanged.

## Take it down

```bash
cd infra && pnpm cdk destroy Scope -c deployment=client-demo
```

The data bucket, the table and the user pool are kept on purpose (`RETAIN`), because in a client's account they hold the client's data. To remove them too, empty the bucket, then delete all three in the console.
