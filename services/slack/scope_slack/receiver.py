"""The Slack receiver (build plan 7.2). Slack wants an answer within 3 seconds, so this does
only three things: check the signature, put the payload on SQS, answer 200. The worker does
everything else.

Forged or replayed requests (bad signature, or a timestamp more than five minutes off) get 401
and are never queued. Slack's URL check (`url_verification`) is answered here, after the same
signature check.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs

from .signature import Refused, verify

MAX_BODY_BYTES = 200_000  # Slack payloads are small; SQS takes 256 KB
QUEUED_TYPES = frozenset({"event_callback", "block_actions"})


def _response(status: int, body: str = "", content_type: str = "text/plain") -> dict[str, Any]:
    return {"statusCode": status, "headers": {"Content-Type": content_type}, "body": body}


def _raw_body(event: dict[str, Any]) -> bytes:
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        return base64.b64decode(body)
    return body.encode()


def receive(
    event: dict[str, Any],
    *,
    secret: str,
    send: Callable[[str], None],
    now: float | None = None,
) -> dict[str, Any]:
    """Handle one Lambda function URL request."""
    if (event.get("requestContext", {}).get("http", {}).get("method") or "POST") != "POST":
        return _response(405, "POST only")
    body = _raw_body(event)
    if len(body) > MAX_BODY_BYTES:
        return _response(413, "too large")
    try:
        verify(secret, event.get("headers") or {}, body, now)
    except Refused as exc:
        return _response(401, str(exc))
    try:
        text = body.decode()
        if text.startswith("payload="):
            payload = json.loads(parse_qs(text)["payload"][0])
        else:
            payload = json.loads(text)
    except (UnicodeDecodeError, ValueError, KeyError):
        return _response(400, "not a Slack payload")
    kind = payload.get("type")
    if kind == "url_verification":
        return _response(200, str(payload.get("challenge", "")))
    if kind not in QUEUED_TYPES:
        return _response(200)
    send(json.dumps(payload))
    return _response(200)
