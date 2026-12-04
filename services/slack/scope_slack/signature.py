"""Slack's request signature check (build plan 7.2).

Slack signs every request with the app's signing secret: `v0=` + hex HMAC-SHA256 of
`v0:<X-Slack-Request-Timestamp>:<raw body>`. A request is refused when the signature does not
match (forged) or the timestamp is more than five minutes from now (replayed). The comparison
is constant-time. https://docs.slack.dev/authentication/verifying-requests-from-slack/
"""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Mapping

WINDOW_SECONDS = 5 * 60


class Refused(Exception):
    """The request did not come from Slack, or came too late. The message says which."""


def _header(headers: Mapping[str, str], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return None


def sign(secret: str, timestamp: str, body: bytes) -> str:
    base = b"v0:" + timestamp.encode() + b":" + body
    return "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()


def verify(secret: str, headers: Mapping[str, str], body: bytes, now: float | None = None) -> None:
    """Raise `Refused` unless Slack signed this body in the last five minutes."""
    if not secret:
        raise Refused("no signing secret is configured")
    timestamp = _header(headers, "X-Slack-Request-Timestamp")
    signature = _header(headers, "X-Slack-Signature")
    if not timestamp or not signature:
        raise Refused("missing signature headers")
    try:
        sent = int(timestamp)
    except ValueError as exc:
        raise Refused("bad timestamp") from exc
    if abs((time.time() if now is None else now) - sent) > WINDOW_SECONDS:
        raise Refused("stale request (possible replay)")
    if not hmac.compare_digest(sign(secret, timestamp, body), signature):
        raise Refused("bad signature")
