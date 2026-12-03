"""Access patterns of the operational table (build plan 3.2). Run against moto locally and
against DynamoDB Local in CI (see conftest.py)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from scope_common.store import SCHEMA, OpsStore


def test_table_matches_schema_and_free_tier(table):
    desc = table.meta.client.describe_table(TableName=table.name)["Table"]
    keys = {k["KeyType"]: k["AttributeName"] for k in desc["KeySchema"]}
    assert keys == {"HASH": "pk", "RANGE": "sk"}
    (index,) = desc["GlobalSecondaryIndexes"]
    assert index["IndexName"] == SCHEMA["index"]["name"]
    reads = SCHEMA["readCapacity"] + SCHEMA["index"]["readCapacity"]
    writes = SCHEMA["writeCapacity"] + SCHEMA["index"]["writeCapacity"]
    assert reads <= 25 and writes <= 25, "must fit the always-free 25 RCU / 25 WCU"


def test_orgs_are_isolated(table):
    a, b = OpsStore(table, "acme"), OpsStore(table, "globex")
    a.put_user("u1", "a@example.com", "owner")
    a.put_settings({"company_name": "Acme"})
    assert b.users() == [] and b.settings() == {} and b.user("u1") is None
    assert a.settings() == {"company_name": "Acme"}


def test_users_and_roles(table):
    s = OpsStore(table, "acme")
    s.put_user("u1", "owner@example.com", "owner")
    s.put_user("u2", "member@example.com", "member")
    assert s.user("u2")["role"] == "member"
    assert [u["sub"] for u in s.users()] == ["u1", "u2"]
    with pytest.raises(ValueError):
        s.put_user("u3", "x@example.com", "admin")


def test_connectors_and_cursors(table):
    s = OpsStore(table, "acme")
    s.put_connector("crm", {"type": "fixture", "kind": "crm", "enabled": True})
    assert s.connectors() == [{"name": "crm", "type": "fixture", "kind": "crm", "enabled": True}]
    assert s.cursor("crm", "deals") is None
    s.put_cursor("crm", "deals", "abc")
    s.put_cursor("crm", "deals", "def")
    assert s.cursor("crm", "deals") == "def"


def test_goals_by_period(table):
    s = OpsStore(table, "acme")
    s.put_goal("2026-Q4", "won_revenue", 416000)
    s.put_goal("2027-Q1", "won_revenue", 450000.5)
    assert [g["target"] for g in s.goals()] == [416000, 450000.5]
    assert s.goals("2026-Q4")[0]["period"] == "2026-Q4"


def test_health_is_latest_run_and_history_is_kept(table):
    s = OpsStore(table, "acme")
    t0 = datetime(2026, 12, 2, 11, 17, tzinfo=UTC)
    s.record_run("sync", "failed", t0, t0 + timedelta(seconds=5), {"error": "rate limited"})
    s.record_run("sync", "succeeded", t0 + timedelta(hours=1), t0 + timedelta(hours=1, minutes=1))
    s.record_run("transform", "succeeded", t0, t0 + timedelta(seconds=20))
    health = {h["component"]: h["status"] for h in s.health()}
    assert health == {"sync": "succeeded", "transform": "succeeded"}
    history = s.runs("2026-12")
    assert [r["status"] for r in history if r["component"] == "sync"] == ["succeeded", "failed"]
    assert {"error": "rate limited"} in [r["detail"] for r in history]


def test_audit_log_is_append_only_and_newest_first(table):
    s = OpsStore(table, "acme")
    first = s.audit("sync.finished", "system", {"records": 10})
    second = s.audit("settings.changed", "u1")
    month = datetime.now(UTC).strftime("%Y-%m")
    log = s.audit_log(month)
    assert len(log) == 2 and first != second
    assert log[0]["at"] >= log[1]["at"]


def test_approval_queue_uses_the_index_oldest_first(table):
    s = OpsStore(table, "acme")
    t0 = datetime(2026, 12, 1, tzinfo=UTC)
    s.put_action("a2", "pending", t0 + timedelta(hours=2), {"type": "create_task"})
    s.put_action("a1", "pending", t0, {"type": "create_note"})
    s.put_action("a3", "approved", t0, {"type": "update_deal"})
    assert [a["id"] for a in s.actions("pending")] == ["a1", "a2"]
    s.put_action("a1", "approved", t0, {"type": "create_note"})
    assert [a["id"] for a in s.actions("pending")] == ["a2"]
    assert OpsStore(table, "other").actions("pending") == []


def test_bad_org_and_naive_times_refused(table):
    with pytest.raises(ValueError):
        OpsStore(table, "a#b")
    with pytest.raises(ValueError):
        OpsStore(table, "acme").record_run("sync", "running", datetime(2026, 12, 2))


def test_insights_are_replaced_and_reviews_come_newest_first(table):
    s = OpsStore(table, "acme")
    assert s.insights() is None and s.reviews() == []
    s.put_insights("2026-12-01", [{"id": "pace", "value": 0.85}])
    s.put_insights("2026-12-02", [{"id": "pace", "value": 0.9}])
    assert s.insights() == {"as_of": "2026-12-02", "cards": [{"id": "pace", "value": 0.9}]}
    for week in ("2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23", "2026-11-30"):
        s.put_review({"week_start": week, "top": [], "narrative": None})
    got = s.reviews(limit=4)
    assert [r["week_start"] for r in got] == [
        "2026-11-30",
        "2026-11-23",
        "2026-11-16",
        "2026-11-09",
    ]
    s.put_review({"week_start": "2026-11-30", "top": [], "narrative": "Written in Phase 5"})
    assert s.reviews(limit=1)[0]["narrative"] == "Written in Phase 5"


def test_readiness_is_one_item_replaced_each_run(table):
    s = OpsStore(table, "acme")
    assert s.readiness() is None
    s.put_readiness(
        {"as_of": "2026-12-01", "score": 70, "areas": [{"id": "duplicates", "score": 64}]}
    )
    s.put_readiness(
        {"as_of": "2026-12-02", "score": 81, "areas": [{"id": "duplicates", "score": 92}]}
    )
    assert s.readiness() == {
        "as_of": "2026-12-02",
        "score": 81,
        "areas": [{"id": "duplicates", "score": 92}],
    }
