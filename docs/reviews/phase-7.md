# Phase 7 review: Slack (built and tested, not installed or deployed)

**Dates:** 2026-12-04 · **Pull request:** [saltylvn/scope#21](https://github.com/saltylvn/scope/pull/21) (with Phase 6)

## What was built

One Slack app that posts as several named helpers, so a team can work with Scope without opening the app.

- **Scheduled posts.** Overnight findings at 6:45 on weekdays, the weekly review on Monday at 8:00, and hourly lead alerts during the working day, each to the channel the owner chooses.
- **Answers when mentioned.** `@Scope what's our total open pipeline?` is answered in the thread by the same Analyst as the Ask screen: reviewed questions with no AI first, with the figure, the period and the query.
- **Approvals with buttons.** Each proposed change arrives with Approve and Reject. Only people mapped to a lead or owner can decide; anyone else gets a private note saying so. A decision in Slack shows on the Approvals screen, and a decision in the app updates the Slack message.
- **Chime-in, off by default.** Where a channel turns it on, Scope may reply once in a thread when a message names a client or deal it holds an insight about and a small model judges the reply helpful. It never posts in the main channel, keeps to a daily cap, and a "not helpful" reaction mutes that topic for a week.
- **A Slack screen in the demo.** A day of `#sales` for each company, recorded from the real worker with a fake connection to Slack and drawn in the app.

```mermaid
flowchart LR
  S[Slack] -->|signed event| R[Receiver<br/>check signature<br/>reply in 3 s] --> Q[(SQS queue<br/>dead letters after 3 tries)]
  Q --> W[Worker]
  W -->|mention| AN[Analyst<br/>rules first]
  W -->|button| AP[Approval queue<br/>same as the app]
  W -->|message| CH{Chime-in<br/>rules, then small model}
  EB[Schedules] --> W
  W -->|postMessage · postEphemeral · update| S
```

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 7.1 Adapter and manifest | Manifest installs in the owner's workspace | **Not yet run**: installing is the owner's step (runbook `slack.md`). `test_manifest_asks_for_what_scope_needs_and_nothing_more`, `test_the_adapter_refuses_any_method_but_scope_own_writes` |
| 7.2 Receiver and worker | Replayed and forged requests rejected | `test_signature_check_accepts_slack_and_refuses_forgery_and_replay`, `test_receiver_queues_signed_events_and_rejects_forged_and_replayed_ones`, `test_receiver_answers_the_url_check_only_when_signed`, `test_receiver_refuses_other_methods_and_huge_bodies`, `test_each_event_is_handled_once_and_other_workspaces_are_ignored`; CDK: "7.2 receiver: public URL checked by Slack's signature, queue with a dead-letter queue" |
| 7.3 Personas | Posts show per-agent names | `test_each_agent_posts_under_its_own_name`; the demo's Slack screen |
| 7.4 Scheduled posts | Posts arrive on schedule | `test_schedules_cover_each_post_kind_once`, `test_scheduled_posts_go_to_their_channels_and_ask_for_each_approval_once`, `test_a_post_with_no_channel_is_skipped`; CDK: "7.4 one schedule per Slack post, in the company's time zone". Arrival in a real workspace waits for the deploy |
| 7.5 Mentions | Benchmark questions work from Slack | `test_benchmark_questions_work_from_slack` (all 20, same figures as the Ask screen), `test_an_unanswerable_mention_says_so_in_the_thread`, `test_text_from_the_crm_cannot_ping_anyone` |
| 7.6 Approvals | Approving in Slack updates the Approvals screen | `test_approving_in_slack_updates_the_approvals_queue`, `test_only_a_lead_or_owner_can_decide_from_slack`, `test_a_second_decision_is_refused_and_the_message_shows_the_first`, `test_a_decision_in_the_app_updates_the_slack_message` |
| 7.7 Chime-in | Tests cover each rule; no call to `conversations.history` anywhere | `test_chime_in_is_off_by_default`, `test_stage1_matches_whole_names_only`, `test_stage2_runs_only_after_stage1_passes`, `test_a_low_confidence_judgement_stays_quiet`, `test_models_off_means_no_chime_in`, `test_chime_in_replies_once_in_the_thread_when_helpful`, `test_the_daily_cap_per_channel_holds_and_resets`, `test_not_helpful_mutes_the_topic_here_for_a_week`, `test_the_chime_in_check_refuses_invented_numbers_and_long_replies`, `test_no_code_calls_conversations_history_or_replies` |
| 7.8 Demo thread view | Visible in the public demo | `test_the_demo_thread_is_the_real_worker_output`; `App.test.tsx` "Phase 7: Slack"; checked in a browser at 375 and 1280 px. Live after the next demo deploy |
| 7.9 Slack's terms | Design updated | **Owner's task**, open (risk R1) |

All checks run in `make check`: 537 Python, 77 web and 43 infrastructure tests. No test calls Slack or Bedrock.

## What was verified

- `chat:write.customize` lets one app post with a different name and icon per message (Slack docs, 2026-12-04).
- Slack signs each request as `v0=` HMAC-SHA256 of `v0:{timestamp}:{body}` and advises refusing requests older than 5 minutes; an app must answer within 3 seconds (2026-12-04).

## What surprised us

- **The `*:history` scopes are still needed,** even though Scope never reads history: Slack sends `message` events only to apps that hold them. The manifest asks for them, and a test fails if either history method appears in the code.
- **The receiver has to be public.** Slack cannot sign AWS requests, so the function URL has no AWS auth and Slack's signature is the check ([decision log](../superpowers/specs/2026-12-02-scope-design.md#23-decision-log)).
- **Concurrency.** Two more functions at 1 each would push Scope past 10 reserved; the API drops from 5 to 3 when Slack is on.
- **A screenshot caught what the tests did not.** The demo copy script did not ship the new `slack.json`, and replies in the real file have no `thread` field, which the test fixture had. Both are fixed, and the fixture now matches the real file.

## Cost

$0 at one small client's volume: two Lambda functions, one queue and its dead-letter queue, three schedules, three alarms (10 in total) and one free parameter, all inside always-free allowances; the Slack app is 1 of the Free plan's 10. With models on, a mention that no reviewed question covers costs one small-model run, limited by the ask cap; chime-in stage 2 is one small-model run per candidate message, limited by each channel's daily cap. The monthly Bedrock budget and its stop cover both.

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **Owner steps before a client uses it:** 7.9 (risk R1), then create the app from the manifest, store the two secrets in Parameter Store, turn `slack.enabled` on, and paste the receiver URL (runbook `slack.md`).
- **A per-channel daily cap for chime-in** defaults to 3; the owner may want 1 at first.
- **Teams or Google Chat** would be a second `ChatAdapter`; nothing outside `slack.py`, `receiver.py` and `blocks.py` knows it is Slack.

## Next

Phase 8, the MCP server. Verify the current MCP specification and the official Python SDK version first.
