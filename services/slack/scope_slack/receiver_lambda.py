"""The receiver's Lambda entry point (build plan 7.2). Kept apart from `lambdas.py` so it
imports only the standard library and boto3: it starts fast and answers Slack inside 3 s.

Environment: SLACK_SECRET_PARAM (SecureString parameter, JSON with `signing_secret`), QUEUE_URL.
"""

from __future__ import annotations

import json
import os
from functools import cache

import boto3

from .receiver import receive


@cache
def _signing_secret(param: str) -> str:
    raw = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    return json.loads(raw).get("signing_secret", "")


def handler(event, _context):
    sqs = boto3.client("sqs")
    return receive(
        event or {},
        secret=_signing_secret(os.environ["SLACK_SECRET_PARAM"]),
        send=lambda body: sqs.send_message(QueueUrl=os.environ["QUEUE_URL"], MessageBody=body),
    )
