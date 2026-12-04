# Runbook: Slack for one client (Phase 7)

Scope's Slack app answers questions in threads, posts the Monday review and overnight findings, takes Approve and Reject on proposed changes, and, only where a channel turns it on, chimes in.

**Nothing here has been deployed or installed yet.** Creating the Slack app and deploying are the owner's steps (AGENTS.md rule 1). Before the first paying client, read risk R1 (design §20) and build plan task 7.9.

## Cost

$0 at one small client's volume. Everything is inside always-free allowances (design §18):

| Resource | What Slack adds | Free allowance |
|---|---|---|
| Lambda | 2 functions: receiver (1 concurrent) and worker (1 concurrent). The API drops from 5 to 3 reserved, so the total stays at 10 | 400,000 GB-seconds, 1M requests a month |
| SQS | 1 queue and 1 dead-letter queue, a few thousand requests a month | 1M requests a month |
| EventBridge Scheduler | 3 schedules: overnight findings, Monday review, lead alerts | 14M invocations a month |
| CloudWatch | 3 alarms (2 functions, dead letters); 10 in total | 10 alarms |
| Parameter Store | 1 SecureString parameter, AWS-managed key | Free (standard parameter) |
| Slack | 1 app, which counts as 1 of the Free plan's 10 | Free plan |

Model calls happen only when the deployment has models on (`agents.modelProvider: "bedrock"`): mentions that no reviewed question covers (limited by `slack.askCapPerDay`, default 0) and chime-in stage 2. Both run on the agents' role, so the monthly Bedrock budget and its stop cover them.

## Steps

1. **Create the app.** At api.slack.com/apps, choose *Create New App → From a manifest*, pick the workspace, and paste `services/slack/manifest.yaml`. Leave the request URLs as they are for now.
2. **Store the secrets.** In CloudShell (never in chat, a file, or the repository):
   ```bash
   aws ssm put-parameter --name /scope/<orgId>/slack --type SecureString --value '{"signing_secret":"…","bot_token":"xoxb-…"}'
   ```
   The signing secret is on the app's *Basic Information* page; the bot token is on *OAuth & Permissions* after *Install to Workspace*.
3. **Turn Slack on for the deployment.** In `infra/config/<deployment>.json`, add `"slack": { "enabled": true, "askCapPerDay": 0 }`, then deploy (runbook `backend.md`).
4. **Point Slack at Scope.** Copy the stack output `SlackReceiverUrl` into both request URLs in the app's manifest (Event Subscriptions and Interactivity), and save. Slack sends a signed URL check, which the receiver answers.
5. **Tell Scope about the workspace.** The org's settings item gets a `slack` block (`services/slack/scope_slack/config.py`): the team id, Scope's bot user id, the channels for each post, and which Slack people map to which Scope users. Only people mapped to a lead or owner can approve from Slack.
6. **Invite the app** to the channels it posts in (`/invite @Scope`). Chime-in stays off until a channel's `chime_in` is set to `true`.

## What Scope never does

- Read channel history: no `conversations.history` or `conversations.replies` (a test fails if either appears in the code). Scope works only from events Slack pushes to it and keeps at most 10 messages of a thread for 24 hours.
- Post in the main channel unprompted: chime-ins go in a thread, at most once per thread, within each channel's daily cap.
- Change anything outside Scope from a button: Approve only moves a proposal through the same approval queue as the app.

## When something goes wrong

- **Events stop arriving:** check the receiver's log group for 401s (a wrong signing secret, or a clock problem) and the `SlackReceiverUrl` in the app's settings.
- **The dead-letter alarm fires:** an event failed three times. Its body is in the `SlackDeadLetters` queue; the worker's log says why.
- **To turn Slack off quickly:** remove the `slack` block from the org's settings. The worker then ignores every event, with no deploy needed.
