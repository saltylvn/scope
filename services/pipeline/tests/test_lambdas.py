"""The nightly pipeline's steps against fake S3 and DynamoDB (build plan 3.3, 3.4, 3.5).

The acceptance checks that need a real account (an execution in Step Functions, objects
expiring in S3) run after deploy; these prove the code those steps run.
"""

from __future__ import annotations

import gzip
import json
from datetime import date

import pytest

from scope_common.store import OpsStore
from scope_connectors.registry import validate
from scope_pipeline.lake import Lake
from scope_pipeline.lambdas import Context, run_metrics, run_notify, run_sync, run_transform
from scope_pipeline.sync import sync_connector

TODAY = date(2026, 12, 2)
ORG = "lumen-lark-creative"
FIXTURE = [
    {
        "name": "crm",
        "type": "fixture",
        "options": {"company_dir": "${SEED_DIR}/lumen-lark-creative"},
    }
]


@pytest.fixture
def ctx(aws, tmp_path):
    env = {
        "ORG_ID": ORG,
        "COMPANY_NAME": "Lumen & Lark Creative",
        "DATA_BUCKET": aws.bucket,
        "TABLE_NAME": aws.table.name,
        "CONNECTORS": json.dumps(FIXTURE),
        "TOPIC_ARN": aws.topic,
        "WORK_DIR": str(tmp_path / "work"),
    }
    return Context(env, s3=aws.s3, dynamodb=aws.dynamodb, sns=aws.sns)


def test_sync_writes_partitioned_raw_files(ctx, seed_root):
    result = run_sync(ctx, TODAY)
    keys = ctx.lake.keys("raw/")
    assert keys, "sync wrote nothing"
    source = json.loads((seed_root / ORG / "truth.json").read_text())["source_system"]
    for key in keys:
        parts = key.split("/")
        assert parts[0] == "raw" and parts[1] == source
        assert parts[3] == f"dt={TODAY.isoformat()}" and parts[4].startswith("part-")

    # Every seeded record arrives, unchanged.
    def lines(blobs):
        return sorted(
            line for blob in blobs for line in gzip.decompress(blob).decode().splitlines() if line
        )

    for obj_dir in (seed_root / ORG / "raw" / source).iterdir():
        seeded = lines(f.read_bytes() for f in obj_dir.glob("dt=*/*.json.gz"))
        synced = lines(ctx.lake.get(k) for k in keys if k.split("/")[2] == obj_dir.name)
        canon = lambda xs: sorted(json.dumps(json.loads(x), sort_keys=True) for x in xs)  # noqa: E731
        assert canon(synced) == canon(seeded), obj_dir.name
    assert result["records"] == sum(
        len(gzip.decompress(ctx.lake.get(k)).decode().splitlines()) for k in keys
    )
    assert {h["component"]: h["status"] for h in ctx.store.health()} == {"sync": "succeeded"}


def test_sync_resumes_after_being_cut_off(aws, seed_root):
    lake = Lake(aws.bucket, aws.s3)
    store = OpsStore(aws.table, ORG)
    (crm,) = validate(
        [{"name": "crm", "type": "fixture", "options": {"company_dir": str(seed_root / ORG)}}]
    )
    first = sync_connector(crm, store, lake, TODAY, page_size=50, max_pages=3)
    assert sum(first.records.values()) == 150
    rest = sync_connector(crm, store, lake, TODAY, page_size=50)
    again = sync_connector(crm, store, lake, TODAY, page_size=50)
    total = sum(crm.build().count(o) for o in crm.build().objects)
    assert sum(rest.records.values()) == total, "resumed run should finish the snapshot"
    assert again.total == 0 and again.skipped, "a finished object is not pulled twice a day"
    lines = sum(len(gzip.decompress(lake.get(k)).splitlines()) for k in lake.keys("raw/"))
    assert lines == total, "no record written twice"


def test_new_day_starts_a_fresh_snapshot(aws, seed_root):
    lake = Lake(aws.bucket, aws.s3)
    store = OpsStore(aws.table, ORG)
    (crm,) = validate(
        [{"name": "crm", "type": "fixture", "options": {"company_dir": str(seed_root / ORG)}}]
    )
    sync_connector(crm, store, lake, TODAY)
    report = sync_connector(crm, store, lake, date(2026, 12, 3))
    assert report.total > 0 and not report.skipped
    days = {k.split("/")[3] for k in lake.keys("raw/")}
    assert days == {"dt=2026-12-02", "dt=2026-12-03"}


def test_full_run_matches_the_demo_build(ctx, aws, tmp_path):
    """sync -> transform -> metrics -> notify, then compare with the local demo build."""
    from scope_pipeline.demo import build_demo

    results = [run_sync(ctx, TODAY), run_transform(ctx, TODAY), run_metrics(ctx, TODAY)]
    run_notify(ctx, results)

    marts = ctx.lake.keys("marts/")
    assert any(k.endswith(".arrow") for k in marts) and any(k.endswith(".parquet") for k in marts)
    assert ctx.lake.keys("curated/")
    snapshot = json.loads(ctx.lake.get("app/snapshot.json"))
    assert json.loads(ctx.lake.get("app/companies.json")) == [
        {"org_id": ORG, "company_name": "Lumen & Lark Creative"}
    ]

    local = tmp_path / "demo"
    build_demo(seed=42, today=TODAY, out=local)
    expected = json.loads((local / ORG / "snapshot.json").read_text())
    assert snapshot == expected, "the deployed pipeline must give the demo's numbers"
    for name in ("insights.json", "reviews.json", "readiness.json"):
        assert json.loads(ctx.lake.get(f"app/{name}")) == json.loads(
            (local / ORG / name).read_text()
        )

    # 4.5 and 4.7: cards and reviews are in the operational table for the API
    stored = ctx.store.insights()
    assert stored is not None and stored["as_of"] == expected["as_of"]
    assert [c["id"] for c in stored["cards"]][:4] == [
        "pace",
        "hygiene",
        "speed_to_lead",
        "client_health",
    ]
    assert len(ctx.store.reviews()) == 4
    assert ctx.store.readiness() == json.loads((local / ORG / "readiness.json").read_text())

    health = {h["component"]: h["status"] for h in ctx.store.health()}
    assert health == dict.fromkeys(("sync", "transform", "metrics", "notify"), "succeeded")


def test_failed_step_is_recorded_and_raised(ctx):
    with pytest.raises(FileNotFoundError):
        run_transform(ctx, TODAY)  # nothing synced yet
    (h,) = ctx.store.health()
    assert h["status"] == "failed" and h["detail"] == {"error": "FileNotFoundError"}


def test_unknown_connector_stops_sync(ctx):
    ctx.env["CONNECTORS"] = json.dumps([{"name": "crm", "type": "salesforce"}])
    from scope_connectors.registry import ConfigError

    with pytest.raises(ConfigError):
        run_sync(ctx, TODAY)


def test_stored_goals_replace_the_demo_goal(ctx):
    ctx.store.put_goal("2026-Q4", "won_revenue", 123000)
    run_sync(ctx, TODAY)
    run_transform(ctx, TODAY)
    run_metrics(ctx, TODAY)
    snapshot = json.loads(ctx.lake.get("app/snapshot.json"))
    assert snapshot["metrics"]["revenue_goal"] == 123000


def test_stored_settings_change_the_lead_target(ctx):
    """4.3: the response target and hours entered in Settings shape the next run."""
    ctx.store.put_settings({"lead_response": {"target_minutes": 5, "day_start": "08:00"}})
    run_sync(ctx, TODAY)
    run_transform(ctx, TODAY)
    run_metrics(ctx, TODAY)
    snapshot = json.loads(ctx.lake.get("app/snapshot.json"))
    assert snapshot["metrics"]["leads_in_target"] < 0.5
