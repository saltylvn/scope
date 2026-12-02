"""DynamoDB for the store tests.

By default the tests run against moto, an in-process fake. Set DYNAMODB_ENDPOINT (CI does, with
the DynamoDB Local container) to run the same tests against DynamoDB Local, which is the
acceptance check for build plan 3.2. Nothing here can reach a real AWS account: the
credentials are fixed dummies and the endpoint is local.
"""

from __future__ import annotations

import os
import uuid

import boto3
import pytest

from scope_common.store import create_table


@pytest.fixture
def dynamodb(monkeypatch):
    for var in ("AWS_PROFILE", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-west-2")
    endpoint = os.environ.get("DYNAMODB_ENDPOINT")
    if endpoint:
        if not endpoint.startswith(("http://localhost", "http://127.0.0.1", "http://dynamodb")):
            raise RuntimeError("DYNAMODB_ENDPOINT must point at a local DynamoDB")
        yield boto3.resource("dynamodb", endpoint_url=endpoint, region_name="us-west-2")
    else:
        from moto import mock_aws

        with mock_aws():
            yield boto3.resource("dynamodb", region_name="us-west-2")


@pytest.fixture
def table(dynamodb):
    t = create_table(dynamodb, f"scope-test-{uuid.uuid4().hex[:8]}")
    t.wait_until_exists()
    yield t
    t.delete()


@pytest.fixture(scope="session")
def seed_root(tmp_path_factory):
    """The three seeded companies, generated once per test session."""
    from datetime import date

    from scope_seed import generate

    out = tmp_path_factory.mktemp("seed-root")
    generate(seed=42, today=date(2026, 12, 2), out=out)
    return out


@pytest.fixture
def seeded_company(seed_root):
    return str(seed_root / "lumen-lark-creative")


@pytest.fixture
def aws(monkeypatch):
    """S3, DynamoDB and SNS faked in-process by moto, with the operational table and a data
    bucket created. Used by the pipeline and API tests; never reaches AWS."""
    from types import SimpleNamespace

    from moto import mock_aws

    for var in ("AWS_PROFILE", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-west-2")
    with mock_aws():
        s3 = boto3.client("s3", region_name="us-west-2")
        s3.create_bucket(
            Bucket="scope-test-data",
            CreateBucketConfiguration={"LocationConstraint": "us-west-2"},
        )
        dynamodb = boto3.resource("dynamodb", region_name="us-west-2")
        table = create_table(dynamodb, "scope-test")
        sns = boto3.client("sns", region_name="us-west-2")
        topic = sns.create_topic(Name="scope-test")["TopicArn"]
        yield SimpleNamespace(
            s3=s3, dynamodb=dynamodb, table=table, sns=sns, topic=topic, bucket="scope-test-data"
        )
