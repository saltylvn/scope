"""The API function's routes (build plan 3.7). Event format: Lambda function URL (payload 2.0).

Environment (set by the CDK stack):
    DATA_BUCKET, TABLE_NAME, ORG_ID
    USER_POOL_ID, AUTH_DOMAIN (the sign-in page's host)
    CLIENT_ID, or CLIENT_ID_PARAMETER: the Parameter Store name holding it
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import boto3
from botocore.config import Config

from scope_common.store import OpsStore

from .auth import Caller, Forbidden, TokenVerifier, Unauthorized

log = logging.getLogger("scope.api")
log.setLevel(logging.INFO)

TOKEN_HEADER = "x-scope-token"  # noqa: S105 (a header name, not a secret)
LINK_SECONDS = 300
SECURITY_HEADERS = {
    "content-type": "application/json",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
}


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
            ("GET", "/api/health"): ("lead", self.health),
            ("GET", "/api/admin/users"): ("owner", self.users),
        }

    # ---------------------------------------------------------------- dispatch

    def handle(self, event: dict[str, Any]) -> dict[str, Any]:
        method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
        path = event.get("rawPath", "/")
        route = self.routes.get((method, path))
        if route is None:
            return _response(404, {"error": "not found"})
        minimum, handler = route
        try:
            caller = None
            if minimum:
                headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
                caller = self.verifier.verify(headers.get(TOKEN_HEADER))
                caller.require(minimum)
            return _response(200, handler(caller))
        except Unauthorized as exc:
            return _response(401, {"error": str(exc)})
        except Forbidden as exc:
            return _response(403, {"error": str(exc)})
        except self.s3.exceptions.NoSuchKey:
            return _response(404, {"error": "no data yet: the pipeline has not run"})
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
