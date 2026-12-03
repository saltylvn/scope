"""API function (build plan 3.7): an unauthenticated call returns 401; a member cannot reach
owner routes. Tokens are signed here with a throwaway RSA key; nothing calls Cognito."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from datetime import UTC, datetime

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from scope_api.app import TOKEN_HEADER, Api

POOL = "us-east-2_TestPool"
CLIENT = "test-client-id"
ISSUER = f"https://cognito-idp.us-east-2.amazonaws.com/{POOL}"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(groups=("member",), key=KEY, **over) -> str:
    now = int(time.time())
    claims = {
        "sub": "user-1",
        "username": "pat",
        "iss": ISSUER,
        "client_id": CLIENT,
        "token_use": "access",
        "iat": now,
        "exp": now + 3600,
        "cognito:groups": list(groups),
        **over,
    }
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})


@pytest.fixture
def api(aws):
    aws.s3.put_object(
        Bucket=aws.bucket,
        Key="app/snapshot.json",
        Body=json.dumps({"as_of": "2026-12-02", "marts": ["deals", "leads"], "metrics": {}}),
    )
    aws.s3.put_object(Bucket=aws.bucket, Key="app/companies.json", Body=b'[{"org_id":"acme"}]')
    env = {
        "DATA_BUCKET": aws.bucket,
        "TABLE_NAME": aws.table.name,
        "ORG_ID": "acme",
        "USER_POOL_ID": POOL,
        "CLIENT_ID": CLIENT,
        "AUTH_DOMAIN": "scope-test.auth.us-east-2.amazoncognito.com",
    }
    return Api(env, s3=aws.s3, dynamodb=aws.dynamodb, keys=lambda _t: KEY.public_key())


def call(api, path, tok=None, method="GET"):
    event = {
        "rawPath": path,
        "requestContext": {"http": {"method": method}},
        "headers": {TOKEN_HEADER: tok} if tok else {},
    }
    r = api.handle(event)
    return r["statusCode"], json.loads(r["body"])


def test_config_is_public(api):
    status, body = call(api, "/api/config")
    assert status == 200 and body["clientId"] == CLIENT and body["userPoolId"] == POOL


@pytest.mark.parametrize("path", ["/api/me", "/api/snapshot", "/api/marts", "/api/health"])
def test_unauthenticated_calls_return_401(api, path):
    assert call(api, path)[0] == 401


@pytest.mark.parametrize(
    "bad",
    [
        token(key=OTHER_KEY),
        token(exp=int(time.time()) - 3600),
        token(iss="https://cognito-idp.us-east-2.amazonaws.com/other"),
        token(client_id="another-app"),
        token(token_use="id"),  # noqa: S106
        "not-a-jwt",
    ],
)
def test_untrustworthy_tokens_return_401(api, bad):
    assert call(api, "/api/me", bad)[0] == 401


def test_role_claim_comes_from_group(api):
    assert call(api, "/api/me", token(["member"]))[1]["role"] == "member"
    assert call(api, "/api/me", token(["member", "owner"]))[1]["role"] == "owner"


def test_no_scope_group_is_403(api):
    assert call(api, "/api/me", token(["admins"]))[0] == 403


def test_member_cannot_reach_owner_or_lead_routes(api):
    assert call(api, "/api/admin/users", token(["member"]))[0] == 403
    assert call(api, "/api/health", token(["member"]))[0] == 403
    assert call(api, "/api/health", token(["lead"]))[0] == 200
    assert call(api, "/api/admin/users", token(["lead"]))[0] == 403
    assert call(api, "/api/admin/users", token(["owner"]))[0] == 200


def test_marts_are_short_lived_links(api):
    status, body = call(api, "/api/marts", token())
    assert status == 200 and set(body["marts"]) == {"deals", "leads"}
    assert body["expires_in"] == 300
    assert "marts/deals.arrow" in body["marts"]["deals"]
    link = body["marts"]["deals"]
    assert link.startswith(f"https://{api.bucket}.s3.us-east-2.amazonaws.com/marts/deals.arrow?")
    assert "X-Amz-Expires=300" in link and "X-Amz-Signature=" in link


def test_app_files_and_unknown_routes(api):
    assert call(api, "/api/companies", token()) == (200, [{"org_id": "acme"}])
    # not built yet: 503, because CloudFront serves the app for any 404
    assert call(api, "/api/metrics", token())[0] == 503
    assert call(api, "/api/nope", token())[0] == 404
    assert call(api, "/api/me", token(), method="POST")[0] == 404


def test_health_shows_pipeline_runs(api):
    from datetime import UTC, datetime

    api.store.record_run("sync", "succeeded", datetime.now(UTC), datetime.now(UTC), {"n": 1})
    status, body = call(api, "/api/health", token(["owner"]))
    assert status == 200 and body["latest"][0]["component"] == "sync"


# ------------------------------------------------------------------ Phase 4


def write(api, path, body, tok, *, raw=None, digest=None):
    data = raw if raw is not None else json.dumps(body).encode()
    headers = {TOKEN_HEADER: tok} if tok else {}
    headers["x-amz-content-sha256"] = digest or hashlib.sha256(data).hexdigest()
    event = {
        "rawPath": path,
        "requestContext": {"http": {"method": "PUT"}},
        "headers": headers,
        "body": base64.b64encode(data).decode(),
        "isBase64Encoded": True,
    }
    r = api.handle(event)
    return r["statusCode"], json.loads(r["body"])


def test_insights_and_reviews_come_from_the_table(api):
    assert call(api, "/api/insights", token())[0] == 503  # before the first run
    api.store.put_insights("2026-12-02", [{"id": "pace"}])
    api.store.put_review({"week_start": "2026-11-23", "top": []})
    assert call(api, "/api/insights", token()) == (
        200,
        {"as_of": "2026-12-02", "cards": [{"id": "pace"}]},
    )
    assert call(api, "/api/reviews", token()) == (200, [{"week_start": "2026-11-23", "top": []}])


def test_readiness_comes_from_the_table(api):
    assert call(api, "/api/readiness", token())[0] == 503
    api.store.put_readiness({"as_of": "2026-12-02", "score": 81})
    assert call(api, "/api/readiness", token()) == (200, {"as_of": "2026-12-02", "score": 81})


def test_a_lead_sets_a_goal_and_it_is_audited(api):
    goal = {"period": "2026-Q4", "metric": "won_revenue", "target": 400000}
    status, body = write(api, "/api/goals", goal, token(["lead"], sub="lead-1"))
    assert status == 200
    assert body["goals"] == [{**goal, "owner_id": None}]
    (entry,) = api.store.audit_log(datetime.now(UTC).strftime("%Y-%m"))
    assert (entry["event"], entry["actor"]) == ("goal.set", "lead-1")


def test_goal_writes_are_checked(api):
    good = {"period": "2026-Q4", "target": 1000}
    assert write(api, "/api/goals", good, None)[0] == 401
    assert write(api, "/api/goals", good, token(["member"]))[0] == 403
    for bad in ({"period": "Q4", "target": 1}, {"period": "2026-Q4", "target": -5}, {"x": 1}):
        status, body = write(api, "/api/goals", bad, token(["owner"]))
        assert status == 400 and "-5" not in body["error"]
    # a body that does not match the hash CloudFront signed is refused
    assert write(api, "/api/goals", good, token(["owner"]), digest="0" * 64)[0] == 400
    assert write(api, "/api/goals", None, token(["owner"]), raw=b"[1]")[0] == 400
    assert write(api, "/api/goals", None, token(["owner"]), raw=b"x" * 5000)[0] == 400
    assert api.store.goals() == []


def test_only_the_owner_changes_lead_response_settings(api):
    change = {"lead_response": {"target_minutes": 30, "day_start": "08:00", "day_end": "18:00"}}
    assert write(api, "/api/settings", change, token(["lead"]))[0] == 403
    status, body = write(api, "/api/settings", change, token(["owner"]))
    assert status == 200 and body["settings"]["lead_response"]["target_minutes"] == 30
    status, body = call(api, "/api/settings", token(["member"]))
    assert status == 200
    assert body["settings"]["lead_response"]["day_start"] == "08:00"
    assert (body["can_edit_goals"], body["can_edit_settings"]) == (False, False)
    bad = {"lead_response": {"day_start": "18:00", "day_end": "08:00"}}
    assert write(api, "/api/settings", bad, token(["owner"]))[0] == 400
