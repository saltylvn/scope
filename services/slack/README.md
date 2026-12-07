# Slack (Phase 7)

One Slack app with a persona per agent (design §10). Nothing here calls `conversations.history`
or `conversations.replies`: Scope only reads the events Slack pushes to it.

| File | What it does |
|---|---|
| `manifest.yaml` | The app manifest the owner pastes into api.slack.com to create the app |
| `scope_slack/adapter.py` | `ChatAdapter`: `post`, `reply`, `ask_approval`, `on_message`; Teams or Google Chat would be a second implementation |
| `scope_slack/slack.py` | The Slack implementation; it may call only `chat.postMessage`, `chat.postEphemeral` and `chat.update` |
| `scope_slack/signature.py` | Slack's request signature check (HMAC-SHA256, five-minute window) |
| `scope_slack/receiver.py` | Lambda: check the signature, put the event on SQS, answer inside 3 seconds |
| `scope_slack/worker.py` | Lambda on SQS: mentions go to the Analyst, buttons go to approvals, messages go through chime-in |
| `scope_slack/chime.py` | The chime-in rules: off by default, two stages, thread-only, one per thread, a daily cap, "not helpful" mutes a topic for a week |
| `scope_slack/state.py` | Short-lived Slack state in the operational table (expires on its own) |
| `scope_slack/blocks.py` | Block Kit messages for answers, approvals and scheduled posts |
| `scope_slack/posts.py` | Scheduled posts: Monday review, nightly findings, lead alerts |
