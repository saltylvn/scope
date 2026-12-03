"""The agent Lambda (build plan 5.3, 5.9) against moto; models off, so no Bedrock."""

from __future__ import annotations

import pytest

from scope_agents.lambdas import run
from scope_common.store import OpsStore


@pytest.fixture
def env(aws, demo_root):
    org = "cedar-pine-home"
    for p in (demo_root / org / "marts").glob("*.parquet"):
        aws.s3.put_object(Bucket=aws.bucket, Key=f"marts/{p.name}", Body=p.read_bytes())
    return {
        "ORG_ID": org,
        "DATA_BUCKET": aws.bucket,
        "TABLE_NAME": "scope-test",
        "MODEL_PROVIDER": "none",
        "TOPIC_ARN": aws.topic,
    }


def test_scheduled_run_records_history_and_proposals(aws, env, tmp_path):
    env["WORK_DIR"] = str(tmp_path)
    out = run({"agent": "pipeline_hygiene"}, env, s3=aws.s3, dynamodb=aws.dynamodb, sns=aws.sns)
    assert out["outcome"] == "rules" and out["proposals"]
    assert out["reason"] == "models are off for this deployment" and out["cost_usd"] == 0
    store = OpsStore(aws.table, env["ORG_ID"])
    assert len(store.actions("pending")) == len(out["proposals"])
    assert [h["component"] for h in store.health()] == ["agent:pipeline_hygiene"]


def test_turning_an_agent_off_stops_its_next_run(aws, env, tmp_path):
    env["WORK_DIR"] = str(tmp_path)
    store = OpsStore(aws.table, env["ORG_ID"])
    store.put_settings({"agents": {"lead_watch": {"enabled": False}}})
    out = run({"agent": "lead_watch"}, env, s3=aws.s3, dynamodb=aws.dynamodb, sns=aws.sns)
    assert out["outcome"] == "off" and store.actions("pending") == []


def test_unknown_agent_is_refused(aws, env):
    with pytest.raises(ValueError):
        run({"agent": "nope"}, env, s3=aws.s3, dynamodb=aws.dynamodb)
