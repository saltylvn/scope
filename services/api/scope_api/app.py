"""The API function's routes (build plan 3.7). Event format: Lambda function URL (payload 2.0).

Environment (set by the CDK stack):
    DATA_BUCKET, TABLE_NAME, ORG_ID
    USER_POOL_ID, AUTH_DOMAIN (the sign-in page's host)
    CLIENT_ID, or CLIENT_ID_PARAMETER: the Parameter Store name holding it
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import boto3
from botocore.config import Config
from pydantic import ValidationError

from scope_common.settings import GoalInput, OrgSettings
from scope_common.store import OpsStore

from .auth import Caller, Forbidden, TokenVerifier, Unauthorized

log = logging.getLogger("scope.api")
log.setLevel(logging.INFO)

TOKEN_HEADER = "x-scope-token"  # noqa: S105 (a header name, not a secret)
BODY_HASH_HEADER = "x-amz-content-sha256"
MAX_BODY_BYTES = 4096
LINK_SECONDS = 300
# Not 404: CloudFront turns every 404 into the app's index.html, for deep links (scope-stack.ts).
NO_DATA = 503
SECURITY_HEADERS = {
    "content-type": "application/json",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
}


class NotFound(Exception):  # noqa: N818
    """404: nothing stored yet, because the pipeline has not run."""


class BadRequest(Exception):  # noqa: N818
    """400: the body is missing, too large, altered, or not valid."""


def _body(event: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    """The JSON body of a write. CloudFront's origin access control signs the body's SHA-256,
    which the browser sends in x-amz-content-sha256 (CloudFront developer guide, checked
    2026-12-03); checking it here as well means a body that does not match is never used."""
    raw = event.get("body") or ""
    data = base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode()
    if not data or len(data) > MAX_BODY_BYTES:
        raise BadRequest("send a JSON body under 4 KB")
    if headers.get(BODY_HASH_HEADER) != hashlib.sha256(data).hexdigest():
        raise BadRequest("the body does not match its x-amz-content-sha256 hash")
    try:
        body = json.loads(data)
    except ValueError as exc:
        raise BadRequest("the body is not JSON") from exc
    if not isinstance(body, dict):
        raise BadRequest("the body must be a JSON object")
    return body


def _invalid(exc: ValidationError) -> BadRequest:
    """Which fields are wrong and why, without echoing what was sent."""
    problems = "; ".join(
        f"{'.'.join(str(p) for p in e['loc']) or 'body'}: {e['msg']}" for e in exc.errors()
    )
    return BadRequest(problems)


def _response(status: int, body: Any) -> dict[str, Any]:
    return {"statusCode": status, "headers": SECURITY_HEADERS, "body": json.dumps(body)}


class Api:
    def __init__(self, env: dict[str, str], *, s3=None, dynamodb=None, keys=None):
        self.env = env
        self.bucket = env["DATA_BUCKET"]
        region = env.get("AWS_REGION", "us-west-2")
        self.s3 = s3 or boto3.client("s3")
        # Signature version 4 and the regional endpoint: links work in every Region and say
        # exactly how long they last.
        self.presigner = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=f"https://s3.{region}.amazonaws.com",
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        )
        table = (dynamodb or boto3.resource("dynamodb")).Table(env["TABLE_NAME"])
        self.store = OpsStore(table, env["ORG_ID"])
        if not env.get("CLIENT_ID"):
            name = env["CLIENT_ID_PARAMETER"]
            env["CLIENT_ID"] = boto3.client("ssm").get_parameter(Name=name)["Parameter"]["Value"]
        self.verifier = TokenVerifier(region, env["USER_POOL_ID"], env["CLIENT_ID"], keys)
        self.routes: dict[tuple[str, str], tuple[str | None, Callable[[Caller | None], Any]]] = {
            ("GET", "/api/config"): (None, self.config),
            ("GET", "/api/me"): ("member", self.me),
            ("GET", "/api/companies"): ("member", lambda c: self._json("app/companies.json")),
            ("GET", "/api/metrics"): ("member", lambda c: self._json("app/metrics.json")),
            ("GET", "/api/snapshot"): ("member", lambda c: self._json("app/snapshot.json")),
            ("GET", "/api/marts"): ("member", self.marts),
            ("GET", "/api/insights"): ("member", self.insights),
            ("GET", "/api/reviews"): ("member", lambda c: self.store.reviews(limit=4)),
            ("GET", "/api/readiness"): ("member", self.readiness),
            ("GET", "/api/settings"): ("member", self.settings),
            ("GET", "/api/health"): ("lead", self.health),
            ("GET", "/api/admin/users"): ("owner", self.users),
        }
        # Writes (task 4.1): the API's first non-GET routes. Each is validated, audited, and
        # takes effect in the browser at once and in the marts at the next nightly run.
        self.writes: dict[tuple[str, str], tuple[str, Callable[[Caller, dict], Any]]] = {
            ("PUT", "/api/goals"): ("lead", self.put_goal),
            ("PUT", "/api/settings"): ("owner", self.put_settings),
        }

    # ---------------------------------------------------------------- dispatch

    def handle(self, event: dict[str, Any]) -> dict[str, Any]:
        method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
        path = event.get("rawPath", "/")
        route = self.routes.get((method, path))
        write = self.writes.get((method, path))
        if route is None and write is None:
            return _response(404, {"error": "not found"})
        headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
        try:
            if write is not None:
                minimum, write_handler = write
                caller = self.verifier.verify(headers.get(TOKEN_HEADER))
                caller.require(minimum)
                return _response(200, write_handler(caller, _body(event, headers)))
            minimum, handler = route  # type: ignore[misc]  (route is set when write is None)
            caller = None
            if minimum:
                caller = self.verifier.verify(headers.get(TOKEN_HEADER))
                caller.require(minimum)
            return _response(200, handler(caller))
        except BadRequest as exc:
            return _response(400, {"error": str(exc)})
        except NotFound:
            return _response(NO_DATA, {"error": "no data yet: the pipeline has not run"})
        except Unauthorized as exc:
            return _response(401, {"error": str(exc)})
        except Forbidden as exc:
            return _response(403, {"error": str(exc)})
        except self.s3.exceptions.NoSuchKey:
            return _response(NO_DATA, {"error": "no data yet: the pipeline has not run"})
        except Exception:
            log.exception(json.dumps({"event": "api.error", "path": path}))
            return _response(500, {"error": "something went wrong"})

    # ---------------------------------------------------------------- routes

    def config(self, _caller: None) -> dict[str, Any]:
        return {
            "region": self.env.get("AWS_REGION", "us-west-2"),
            "userPoolId": self.env["USER_POOL_ID"],
            "clientId": self.env["CLIENT_ID"],
            "authDomain": self.env.get("AUTH_DOMAIN", ""),
        }

    def me(self, caller: Caller) -> dict[str, Any]:
        return {"sub": caller.sub, "username": caller.username, "role": caller.role}

    def _json(self, key: str) -> Any:
        return json.loads(self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read())

    def marts(self, _caller: Caller) -> dict[str, Any]:
        snapshot = self._json("app/snapshot.json")
        links = {
            name: self.presigner.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": f"marts/{name}.arrow"},
                ExpiresIn=LINK_SECONDS,
            )
            for name in snapshot["marts"]
        }
        return {"expires_in": LINK_SECONDS, "marts": links}

    def insights(self, _caller: Caller) -> dict[str, Any]:
        stored = self.store.insights()
        if stored is None:
            raise NotFound
        return stored

    def readiness(self, _caller: Caller) -> dict[str, Any]:
        stored = self.store.readiness()
        if stored is None:
            raise NotFound
        return stored

    def _settings(self) -> OrgSettings:
        return OrgSettings.from_store(self.store.settings(), self.env.get("TIME_ZONE"))

    def settings(self, caller: Caller) -> dict[str, Any]:
        """Goals and the settings that shape the insights, with what this person may change."""
        return {
            "goals": self.store.goals(),
            "settings": self._settings().model_dump(mode="json"),
            "can_edit_goals": caller.role in ("lead", "owner"),
            "can_edit_settings": caller.role == "owner",
        }

    def put_goal(self, caller: Caller, body: dict[str, Any]) -> dict[str, Any]:
        try:
            goal = GoalInput.model_validate(body)
        except ValidationError as exc:
            raise _invalid(exc) from exc
        self.store.put_goal(goal.period, goal.metric, goal.target)
        self.store.audit("goal.set", caller.sub, goal.model_dump())
        return {"goals": self.store.goals()}

    def put_settings(self, caller: Caller, body: dict[str, Any]) -> dict[str, Any]:
        current = self._settings().model_dump(mode="json")
        try:
            merged = OrgSettings.model_validate({**current, **body})
        except ValidationError as exc:
            raise _invalid(exc) from exc
        stored = self.store.settings()
        self.store.put_settings({**stored, **merged.model_dump(mode="json")})
        self.store.audit("settings.set", caller.sub, merged.model_dump(mode="json"))
        return {"settings": merged.model_dump(mode="json")}

    def health(self, _caller: Caller) -> dict[str, Any]:
        month = datetime.now(UTC).strftime("%Y-%m")
        return {"latest": self.store.health(), "runs": self.store.runs(month)[:50]}

    def users(self, _caller: Caller) -> dict[str, Any]:
        return {"users": self.store.users()}


_API: Api | None = None


def handler(event, _context):
    global _API
    if _API is None:
        _API = Api(dict(os.environ))
    return _API.handle(event)
