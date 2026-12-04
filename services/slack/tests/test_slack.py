"""Phase 7: Slack (build plan 7.1–7.7, design §10). No test talks to Slack: a recorder plays
the Web API, and the receiver is fed signed requests built here."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from urllib.parse import urlencode

import pytest
import yaml
from slack_fixtures import CHAN, LEAD, MEMBER, ORG, QUIET, STRANGER, TEAM, make_worker, propose

from scope_agents.library import chime_in_check
from scope_agents.models import ModelSettings
from scope_agents.tools import RunContext
from scope_pipeline import ask_rules
from scope_pipeline.ask import AskDatabase
from scope_slack import blocks
from scope_slack.adapter import Incoming
from scope_slack.chime import Topic, stage1
from scope_slack.config import SlackConfig
from scope_slack.posts import SCHEDULES, post_scheduled
from scope_slack.receiver import receive
from scope_slack.signature import Refused, sign, verify
from scope_slack.slack import SlackAdapter

ROOT = Path(__file__).resolve().parents[3]
SECRET = "test-signing-secret"  # noqa: S105 (a test value, not a credential)
NOW = 1_765_000_000
WRONG = "guessed-secret"  # noqa: S105 (a test value)


def signed(body: str, ts: int = NOW, secret: str = SECRET, **extra) -> dict:
    return {
        "headers": {
            "X-Slack-Request-Timestamp": str(ts),
            "X-Slack-Signature": sign(secret, str(ts), body.encode()),
            **extra,
        },
        "body": body,
        "requestContext": {"http": {"method": "POST"}},
    }


def mention(text: str, ts="1733.000100", event_id="Ev1", channel=CHAN, thread_ts=None) -> Incoming:
    return Incoming(
        kind="mention",
        team=TEAM,
        channel=channel,
        user=LEAD,
        ts=ts,
        text=f"<@U0BOT> {text}",
        thread_ts=thread_ts,
        event_id=event_id,
    )


def message(text: str, ts="1733.000200", event_id="Ev2", channel=CHAN, thread_ts=None) -> Incoming:
    return Incoming(
        kind="message",
        team=TEAM,
        channel=channel,
        user=MEMBER,
        ts=ts,
        text=text,
        thread_ts=thread_ts,
        event_id=event_id,
    )


# ------------------------------------------------------------------ 7.1 manifest and adapter


def test_manifest_asks_for_what_scope_needs_and_nothing_more():
    m = yaml.safe_load((ROOT / "services/slack/manifest.yaml").read_text())
    scopes = set(m["oauth_config"]["scopes"]["bot"])
    assert scopes == {
        "app_mentions:read",
        "chat:write",
        "chat:write.customize",
        "channels:history",
        "groups:history",
        "reactions:read",
    }
    assert m["settings"]["socket_mode_enabled"] is False
    assert set(m["settings"]["event_subscriptions"]["bot_events"]) == {
        "app_mention",
        "message.channels",
        "message.groups",
        "reaction_added",
    }
    assert m["settings"]["interactivity"]["is_enabled"] is True


def test_the_adapter_refuses_any_method_but_scope_own_writes(recorder):
    a = SlackAdapter(recorder)
    for method in ("conversations.history", "conversations.replies", "users.list", "chat.delete"):
        with pytest.raises(PermissionError):
            a._call(method, {})
    assert recorder.calls == []


def test_no_code_calls_conversations_history_or_replies():
    pattern = re.compile(r"""["']conversations\.(history|replies)["']""")
    files = [
        p
        for d in ("services", "apps/web/src", "infra/lib")
        for p in (ROOT / d).rglob("*")
        if p.suffix in {".py", ".ts", ".tsx"}
        and "tests" not in p.parts
        and "node_modules" not in p.parts
    ]
    assert files
    offenders = [str(p) for p in files if pattern.search(p.read_text(errors="ignore"))]
    assert offenders == []


def test_each_agent_posts_under_its_own_name(worker, recorder, store, clock):
    worker.handle(mention("How much revenue have we won this quarter?"))
    post_scheduled(worker, "findings")
    names = {p.get("username") for _, p in recorder.calls}
    assert {"Scope Analyst", "Scope Pipeline"} <= names
    assert all(p.get("icon_emoji") for m, p in recorder.calls if m == "chat.postMessage")


def test_bot_messages_and_edits_are_ignored():
    a = SlackAdapter(lambda m, p: {"ok": True}, bot_user="U0BOT")
    base = {"type": "event_callback", "team_id": TEAM, "event_id": "Ev9"}
    assert (
        a.on_message({**base, "event": {"type": "message", "bot_id": "B1", "text": "hi"}}) is None
    )
    assert (
        a.on_message({**base, "event": {"type": "message", "user": "U0BOT", "text": "hi"}}) is None
    )
    assert (
        a.on_message({**base, "event": {"type": "message", "subtype": "message_changed"}}) is None
    )
    got = a.on_message(
        {
            **base,
            "event": {
                "type": "app_mention",
                "user": LEAD,
                "text": "<@U0BOT> hi",
                "channel": CHAN,
                "ts": "1.2",
            },
        }
    )
    assert got is not None and got.kind == "mention" and got.thread == "1.2"


# ------------------------------------------------------------------ 7.2 receiver


def test_signature_check_accepts_slack_and_refuses_forgery_and_replay():
    body = b'{"type":"event_callback"}'
    headers = {
        "X-Slack-Request-Timestamp": str(NOW),
        "X-Slack-Signature": sign(SECRET, str(NOW), body),
    }
    verify(SECRET, headers, body, now=NOW + 10)
    with pytest.raises(Refused, match="bad signature"):
        verify("another-secret", headers, body, now=NOW)
    with pytest.raises(Refused, match="bad signature"):
        verify(SECRET, headers, body + b" ", now=NOW)
    with pytest.raises(Refused, match="stale"):
        verify(SECRET, headers, body, now=NOW + 6 * 60)
    with pytest.raises(Refused, match="missing"):
        verify(SECRET, {}, body, now=NOW)
    with pytest.raises(Refused, match="no signing secret"):
        verify("", headers, body, now=NOW)


def test_receiver_queues_signed_events_and_rejects_forged_and_replayed_ones():
    queued: list[str] = []
    event = json.dumps(
        {"type": "event_callback", "event_id": "Ev1", "event": {"type": "app_mention"}}
    )
    ok = receive(signed(event), secret=SECRET, send=queued.append, now=NOW)
    assert ok["statusCode"] == 200 and len(queued) == 1

    forged = signed(event, secret=WRONG)
    assert receive(forged, secret=SECRET, send=queued.append, now=NOW)["statusCode"] == 401
    replayed = receive(signed(event), secret=SECRET, send=queued.append, now=NOW + 301)
    assert replayed["statusCode"] == 401
    tampered = signed(event)
    tampered["body"] = event.replace("app_mention", "message")
    assert receive(tampered, secret=SECRET, send=queued.append, now=NOW)["statusCode"] == 401
    assert len(queued) == 1


def test_receiver_answers_the_url_check_only_when_signed():
    body = json.dumps({"type": "url_verification", "challenge": "abc123"})
    out = receive(signed(body), secret=SECRET, send=lambda _: None, now=NOW)
    assert out["statusCode"] == 200 and out["body"] == "abc123"
    assert (
        receive(signed(body, secret=WRONG), secret=SECRET, send=lambda _: None, now=NOW)[
            "statusCode"
        ]
        == 401
    )


def test_receiver_takes_button_presses_and_base64_bodies():
    queued: list[str] = []
    payload = {"type": "block_actions", "actions": [{"action_id": blocks.APPROVE, "value": "a1"}]}
    body = urlencode({"payload": json.dumps(payload)})
    req = signed(body)
    req["body"] = base64.b64encode(body.encode()).decode()
    req["isBase64Encoded"] = True
    assert receive(req, secret=SECRET, send=queued.append, now=NOW)["statusCode"] == 200
    assert json.loads(queued[0])["type"] == "block_actions"


def test_receiver_refuses_other_methods_and_huge_bodies():
    get = signed("{}")
    get["requestContext"]["http"]["method"] = "GET"
    assert receive(get, secret=SECRET, send=lambda _: None, now=NOW)["statusCode"] == 405
    big = signed("x" * 300_000)
    assert receive(big, secret=SECRET, send=lambda _: None, now=NOW)["statusCode"] == 413


def test_each_event_is_handled_once_and_other_workspaces_are_ignored(worker, recorder):
    assert worker.handle(mention("open pipeline?", event_id="EvSame")).startswith("answered")
    assert worker.handle(mention("open pipeline?", event_id="EvSame")) == "ignored: already handled"
    other = Incoming(
        kind="mention", team="T0OTHER", channel=CHAN, user=LEAD, ts="1", text="hi", event_id="EvX"
    )
    assert worker.handle(other) == "ignored: another workspace"
    assert recorder.methods() == ["chat.postMessage"]


# ------------------------------------------------------------------ 7.5 mentions


def test_benchmark_questions_work_from_slack(demo_root, table, store, config, recorder, clock):
    db = AskDatabase(demo_root / ORG / "marts")
    worker = make_worker(
        table,
        store,
        config,
        recorder,
        clock,
        ask=lambda q: {"answered": True, **ask_rules.answer(db, q)},
    )
    bench = yaml.safe_load((ROOT / "data/ask/benchmark.yaml").read_text())["questions"]
    assert len(bench) == 20
    for i, q in enumerate(bench):
        expected = ask_rules.answer(db, q["question"])
        worker.handle(mention(q["question"], ts=f"1733.{i:06d}", event_id=f"Ev{i}"))
        method, payload = recorder.calls[-1]
        assert method == "chat.postMessage"
        assert payload["thread_ts"] == f"1733.{i:06d}", "answers go in the thread"
        assert blocks.figure(expected["unit"], expected["figure"]) in payload["text"], q["question"]
        flat = json.dumps(payload["blocks"])
        assert "Period:" in flat and "How this was calculated" in flat
    db.close()


def test_an_unanswerable_mention_says_so_in_the_thread(worker, recorder):
    worker.handle(mention("what's the weather?", thread_ts="1733.000001"))
    _, payload = recorder.calls[-1]
    assert payload["thread_ts"] == "1733.000001" and payload["text"] == "No rule."


def test_text_from_the_crm_cannot_ping_anyone():
    text, bl = blocks.approval(
        {"id": "a1", "title": "<!channel> & <@U1>", "reason": "r", "preview": "p"}
    )
    assert "<!channel>" not in json.dumps(
        bl
    ) and "&lt;!channel&gt; &amp; &lt;@U1&gt;" in json.dumps(bl)


# ------------------------------------------------------------------ 7.6 approvals


def press(worker, action_id, user=LEAD, button=blocks.APPROVE, ts="1733.000900", n=1):
    return worker.handle(
        Incoming(
            kind="action",
            team=TEAM,
            channel=CHAN,
            user=user,
            ts=ts,
            action=button,
            value=action_id,
            event_id=f"action:{user}{n}",
        )
    )


def test_approving_in_slack_updates_the_approvals_queue(worker, recorder, store, clock):
    action = propose(store, clock)
    worker.ask_for_approval(CHAN, action)
    flat = json.dumps(recorder.calls[-1][1]["blocks"])
    assert blocks.APPROVE in flat and blocks.REJECT in flat
    assert press(worker, action["id"]) == "approved"
    decided = worker.approvals.get(action["id"])
    assert decided["status"] == "approved" and decided["decided_by"] == "slack:lee@example.com"
    assert worker.approvals.queue("pending") == []
    method, payload = recorder.calls[-1]
    assert method == "chat.update" and "Approved by lee@example.com" in json.dumps(
        payload["blocks"]
    )
    assert "actions" not in [b["type"] for b in payload["blocks"]], "no buttons after a decision"


def test_only_a_lead_or_owner_can_decide_from_slack(worker, recorder, store, clock):
    action = propose(store, clock)
    assert press(worker, action["id"], user=MEMBER) == "refused: not a lead or owner"
    assert press(worker, action["id"], user=STRANGER, n=2) == "refused: not a lead or owner"
    assert worker.approvals.get(action["id"])["status"] == "pending"
    assert recorder.methods() == ["chat.postEphemeral", "chat.postEphemeral"]


def test_a_second_decision_is_refused_and_the_message_shows_the_first(
    worker, recorder, store, clock
):
    action = propose(store, clock)
    press(worker, action["id"], button=blocks.REJECT)
    out = press(worker, action["id"], n=2)
    assert out.startswith("refused: action is already rejected")
    assert worker.approvals.get(action["id"])["status"] == "rejected"
    assert recorder.methods()[-2:] == ["chat.postEphemeral", "chat.update"]


def test_a_decision_in_the_app_updates_the_slack_message(worker, recorder, store, clock):
    action = propose(store, clock)
    worker.ask_for_approval(CHAN, action)
    decided = worker.approvals.approve(action["id"], "user:ann", "from the app")
    assert worker.sync_decision(decided) is True
    method, payload = recorder.calls[-1]
    assert method == "chat.update" and "Approved by user:ann" in json.dumps(payload["blocks"])


# ------------------------------------------------------------------ 7.7 chime-in

TOPICS = [
    Topic("client:182", ("Jessup Residence",), "Jessup Residence turned red: no reply in 65 days.")
]


def helpful(reply="Heads up: Jessup Residence has not replied in 65 days.", confidence=0.9):
    calls = []

    def stage2(text, topic):
        calls.append(text)
        return {"helpful": True, "confidence": confidence, "reply": reply}

    stage2.calls = calls  # type: ignore[attr-defined]
    return stage2


@pytest.fixture
def chime_worker(table, store, config, recorder, clock):
    store.put_insights("2026-12-04", [])
    propose(store, clock)
    return make_worker(table, store, config, recorder, clock, stage2=helpful())


def test_stage1_matches_whole_names_only():
    assert stage1("Any news from Jessup Residence?", TOPICS) is not None
    assert stage1("jessup residence again", TOPICS) is not None
    assert stage1("Jessup Residences are nice", TOPICS) is None
    assert stage1("lunch?", TOPICS) is None


def test_chime_in_replies_once_in_the_thread_when_helpful(chime_worker, recorder):
    out = chime_worker.handle(message("Has anyone heard from Jessup Residence?"))
    assert out == "chimed in on client:182"
    _, payload = recorder.calls[-1]
    assert payload["thread_ts"] == "1733.000200", "never in the main channel"
    again = chime_worker.handle(
        message(
            "Jessup Residence still quiet",
            ts="1733.000300",
            thread_ts="1733.000200",
            event_id="Ev3",
        )
    )
    assert again == "quiet: already replied once in this thread"


def test_chime_in_is_off_by_default(chime_worker, recorder):
    out = chime_worker.handle(message("Jessup Residence?", channel=QUIET))
    assert out == "quiet: chime-in is off in this channel" and recorder.calls == []


def test_stage2_runs_only_after_stage1_passes(chime_worker, recorder):
    assert (
        chime_worker.handle(message("Who wants lunch?"))
        == "quiet: stage 1: nothing Scope holds an insight about"
    )
    assert chime_worker.stage2.calls == []  # type: ignore[attr-defined]


def test_a_low_confidence_judgement_stays_quiet(table, store, config, recorder, clock):
    propose(store, clock)
    w = make_worker(table, store, config, recorder, clock, stage2=helpful(confidence=0.4))
    assert w.handle(message("Jessup Residence?")) == "quiet: stage 2: a reply would not help enough"


def test_models_off_means_no_chime_in(table, store, config, recorder, clock):
    propose(store, clock)
    w = make_worker(table, store, config, recorder, clock, stage2=None)
    assert (
        w.handle(message("Jessup Residence?"))
        == "quiet: stage 2 needs the model, and models are off"
    )


def test_the_daily_cap_per_channel_holds_and_resets(chime_worker, recorder, clock):
    for i in range(2):
        assert chime_worker.handle(
            message("Jessup Residence?", ts=f"1733.10{i}", event_id=f"E{i}")
        ).startswith("chimed")
    assert chime_worker.handle(message("Jessup Residence?", ts="1733.109", event_id="E9")) == (
        "quiet: daily cap reached for this channel"
    )
    clock.advance(days=1)
    assert chime_worker.handle(
        message("Jessup Residence?", ts="1733.200", event_id="E10")
    ).startswith("chimed")


def test_not_helpful_mutes_the_topic_here_for_a_week(chime_worker, recorder, store, clock):
    chime_worker.handle(message("Jessup Residence?"))
    reply_ts = f"1733.{len(recorder.calls):06d}"  # the recorder numbers its replies
    react = Incoming(
        kind="reaction",
        team=TEAM,
        channel=CHAN,
        user=MEMBER,
        ts=reply_ts,
        action="-1",
        event_id="EvR",
    )
    assert chime_worker.handle(react) == "muted client:182 for a week"
    assert chime_worker.handle(message("Jessup Residence again?", ts="1733.5", event_id="E5")) == (
        "quiet: topic muted here after a 'not helpful'"
    )
    events = [e["event"] for e in store.audit_log(clock().strftime("%Y-%m"))]
    assert "slack.not_helpful" in events and "slack.chime" in events
    clock.advance(days=8)
    assert chime_worker.handle(message("Jessup Residence?", ts="1733.6", event_id="E6")).startswith(
        "chimed"
    )


def test_reactions_on_other_messages_do_nothing(chime_worker):
    react = Incoming(
        kind="reaction",
        team=TEAM,
        channel=CHAN,
        user=MEMBER,
        ts="999.1",
        action="-1",
        event_id="EvR2",
    )
    assert chime_worker.handle(react) == "ignored: not one of Scope's chime-ins"


def test_the_chime_in_check_refuses_invented_numbers_and_long_replies():
    ctx = RunContext(
        org_id=ORG,
        agent_id="chime_in",
        run_id="r",
        catalogue=None,
        con=None,
        chime={"topic": "client:182", "insight": "No reply in 65 days; renewal in 28 days"},
    )
    good = chime_in_check(
        ctx,
        {},
        json.dumps(
            {"helpful": True, "confidence": 0.8, "reply": "No reply in 65 days, renewal in 28."}
        ),
    )
    assert good.model_text_kept
    invented = chime_in_check(
        ctx, {}, json.dumps({"helpful": True, "confidence": 0.8, "reply": "They owe $40,000."})
    )
    assert not invented.model_text_kept and "unsupported numbers" in invented.note
    long = chime_in_check(
        ctx, {}, json.dumps({"helpful": True, "confidence": 1, "reply": "word " * 61})
    )
    assert not long.model_text_kept
    assert not chime_in_check(ctx, {}, "sure!").model_text_kept


def test_with_models_off_the_judge_costs_nothing():
    from scope_agents.chime_in import judge

    out = judge(
        "Jessup?",
        "client:182",
        "insight",
        org_id=ORG,
        models=ModelSettings(provider="none"),
        budget=None,
    )  # type: ignore[arg-type]
    assert out == {"helpful": False, "confidence": 0.0, "reply": "", "cost_usd": 0.0}


# ------------------------------------------------------------------ 7.4 scheduled posts


def test_schedules_cover_each_post_kind_once():
    kinds = [s["post"] for s in SCHEDULES]
    assert sorted(kinds) == ["findings", "leads", "review"]
    assert all(len(s["cron"].split()) == 5 for s in SCHEDULES)


def test_scheduled_posts_go_to_their_channels_and_ask_for_each_approval_once(
    worker, recorder, store, clock
):
    store.put_review(
        {
            "week_start": "2026-11-23",
            "week_end": "2026-11-29",
            "summary": "Good week.",
            "top": [{"headline": "Revenue won: $21,950"}],
            "measures": [],
        }
    )
    assert post_scheduled(worker, "review") == "posted review"
    assert recorder.calls[-1][1]["channel"] == CHAN and "Revenue won" in json.dumps(
        recorder.calls[-1][1]
    )
    propose(store, clock)
    propose(store, clock, name="Avery Lead", agent="lead_watch", target_id="L1")
    assert post_scheduled(worker, "findings") == "posted findings: 1 item(s)"
    assert post_scheduled(worker, "leads") == "posted leads: 1 item(s)"
    assert post_scheduled(worker, "findings") == "posted findings: 0 item(s)"
    assert post_scheduled(worker, "leads") == "skipped: no new waiting leads"
    approval_posts = [
        p for _, p in recorder.calls if blocks.APPROVE in json.dumps(p.get("blocks", []))
    ]
    assert len(approval_posts) == 2


def test_a_post_with_no_channel_is_skipped(table, store, recorder, clock):
    cfg = SlackConfig(team_id=TEAM)
    w = make_worker(table, store, cfg, recorder, clock)
    assert post_scheduled(w, "review") == "skipped: no channel set for review"
    assert recorder.calls == []


def test_slack_settings_are_validated():
    with pytest.raises(ValueError):
        SlackConfig.model_validate({"team_id": "not a team"})
    with pytest.raises(ValueError):
        SlackConfig.model_validate({"team_id": TEAM, "channels": {CHAN: {"daily_cap": 99}}})
    assert SlackConfig.from_settings({}) is None
    assert SlackConfig(team_id=TEAM).channel("C0ANY").chime_in is False


# ------------------------------------------------------------------ Lambda wiring


def test_the_worker_lambda_does_nothing_until_slack_is_set_up(dynamodb, table):
    from scope_slack.lambdas import work

    env = {"TABLE_NAME": table.name, "ORG_ID": ORG}
    out = work(
        {"Records": [{"messageId": "m1", "body": "{}"}]},
        env,
        dynamodb=dynamodb,
        transport=lambda m, p: pytest.fail("Slack must not be called"),
    )
    assert out == {"batchItemFailures": []}


def test_the_worker_lambda_runs_queued_events_and_schedules(
    dynamodb, table, store, config, recorder
):
    from scope_slack.lambdas import work

    store.put_settings({"slack": config.model_dump()})
    env = {"TABLE_NAME": table.name, "ORG_ID": ORG, "MODEL_PROVIDER": "none"}
    store.put_review(
        {
            "week_start": "2026-11-23",
            "week_end": "2026-11-29",
            "summary": "Fine.",
            "top": [],
            "measures": [],
        }
    )
    assert work({"scheduled": "review"}, env, dynamodb=dynamodb, transport=recorder) == {
        "result": "posted review"
    }
    reaction = {
        "type": "event_callback",
        "team_id": TEAM,
        "event_id": "EvL",
        "event": {
            "type": "reaction_added",
            "user": MEMBER,
            "reaction": "+1",
            "item": {"channel": CHAN, "ts": "1.1"},
        },
    }
    bad = {"messageId": "m2", "body": "not json"}
    out = work(
        {"Records": [{"messageId": "m1", "body": json.dumps(reaction)}, bad]},
        env,
        dynamodb=dynamodb,
        transport=recorder,
    )
    assert out == {"batchItemFailures": [{"itemIdentifier": "m2"}]}


# ------------------------------------------------------------------ 7.8 demo


def test_the_demo_thread_is_the_real_worker_output(demo_root, table):
    from datetime import UTC, datetime

    from scope_slack.demo import QUESTION, company_slack

    as_of = datetime(2026, 12, 2, tzinfo=UTC)
    out = company_slack(demo_root / ORG, as_of, "America/Chicago", table)
    assert set(out["methods"]) <= {"chat.postMessage", "chat.update"}
    msgs = out["messages"]
    question = next(m for m in msgs if m.get("person"))
    assert QUESTION in question["text"] and len(question["thread"]) == 1
    db = AskDatabase(demo_root / ORG / "marts")
    expected = ask_rules.answer(db, QUESTION)
    db.close()
    answer = question["thread"][0]
    assert blocks.figure(expected["unit"], expected["figure"]) in answer["text"]
    assert answer["persona"] == "Scope Analyst"
    edited = [m for m in msgs if m.get("edited")]
    assert len(edited) == 1 and "Approved by sales.lead@example.com" in json.dumps(edited[0])
    assert any(m["persona"] == "Scope Briefing" for m in msgs)
    assert [float(m["ts"]) for m in msgs] == sorted(float(m["ts"]) for m in msgs)
