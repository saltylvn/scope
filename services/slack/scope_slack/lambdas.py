"""Lambda entry points for Slack (build plan 7.2).

Environment (set by the CDK stack):
    SLACK_SECRET_PARAM   name of a SecureString parameter holding
                         {"signing_secret": ..., "bot_token": ...}; the owner creates it
                         (it is a secret, so CloudFormation never sees its value)
    QUEUE_URL            receiver only: the SQS queue
    ORG_ID, TABLE_NAME, DATA_BUCKET, MODEL_PROVIDER, MONTHLY_BUDGET_USD, ASK_CAP_PER_DAY
                         worker only, as for the agents function

Slack is off unless the org's settings hold a `slack` block (`config.SlackConfig`): the worker
then ignores every event.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from functools import cache
from pathlib import Path
from typing import Any

import boto3

from .adapter import Incoming
from .config import SlackConfig
from .posts import post_scheduled
from .receiver import receive
from .slack import SlackAdapter, https_transport
from .state import SlackState
from .worker import Worker

log = logging.getLogger("scope.slack")
log.setLevel(logging.INFO)


@cache
def _secrets(param: str) -> dict[str, str]:
    value = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    return json.loads(value)


def receiver_handler(event, _context):
    env = os.environ
    sqs = boto3.client("sqs")
    secret = _secrets(env["SLACK_SECRET_PARAM"]).get("signing_secret", "")
    return receive(
        event or {},
        secret=secret,
        send=lambda body: sqs.send_message(QueueUrl=env["QUEUE_URL"], MessageBody=body),
    )


def build_worker(env: dict[str, str], *, dynamodb=None, s3=None, transport=None) -> Worker | None:
    """Everything the worker needs, or None when this org has not set up Slack."""
    from scope_agents.actions import Approvals
    from scope_agents.analyst import ask
    from scope_agents.ask_cap import AskCap
    from scope_agents.budget import Budget
    from scope_agents.chime_in import judge
    from scope_agents.models import ModelSettings
    from scope_common.store import OpsStore
    from scope_pipeline.ask import AskDatabase
    from scope_pipeline.lake import Lake

    table = (dynamodb or boto3.resource("dynamodb")).Table(env["TABLE_NAME"])
    store = OpsStore(table, env["ORG_ID"])
    config = SlackConfig.from_settings(store.settings())
    if config is None:
        return None
    models = ModelSettings(provider=env.get("MODEL_PROVIDER", "none"))  # type: ignore[arg-type]
    budget = Budget(table, float(env.get("MONTHLY_BUDGET_USD", "1")))
    cap = AskCap(table, int(env.get("ASK_CAP_PER_DAY", "0")))
    db_holder: dict[str, AskDatabase] = {}

    def answer(question: str) -> dict[str, Any]:
        if "db" not in db_holder:
            work = Path(env.get("WORK_DIR", "/tmp/scope")) / "slack"  # noqa: S108 (Lambda scratch)
            shutil.rmtree(work, ignore_errors=True)
            Lake(env["DATA_BUCKET"], s3).download("marts/", work / "marts")
            db_holder["db"] = AskDatabase(work / "marts")
        return ask(
            question,
            db_holder["db"],
            org_id=env["ORG_ID"],
            models=models,
            budget=budget,
            store=store,
            cap=cap,
        )

    def stage2(text: str, topic) -> dict[str, Any]:
        return judge(
            text,
            topic.key,
            topic.insight,
            org_id=env["ORG_ID"],
            models=models,
            budget=budget,
            store=store,
        )

    if transport is None:
        transport = https_transport(_secrets(env["SLACK_SECRET_PARAM"])["bot_token"])
    return Worker(
        adapter=SlackAdapter(transport, config.bot_user),
        state=SlackState(table, env["ORG_ID"]),
        config=config,
        store=store,
        approvals=Approvals(store),
        ask=answer,
        stage2=stage2 if models.provider != "none" else None,
    )


def work(event: dict[str, Any], env: dict[str, str], **deps) -> dict[str, Any]:
    worker = build_worker(env, **deps)
    if worker is None:
        log.info(json.dumps({"event": "slack.off"}))
        return {"batchItemFailures": []}
    if "scheduled" in event:
        return {"result": post_scheduled(worker, str(event["scheduled"]))}
    failures = []
    for record in event.get("Records", []):
        try:
            msg: Incoming | None = worker.adapter.on_message(json.loads(record["body"]))  # type: ignore[attr-defined]
            if msg is not None:
                worker.handle(msg)
        except Exception:  # noqa: BLE001 (one bad event must not block the batch)
            log.exception("slack.event_failed")
            failures.append({"itemIdentifier": record.get("messageId", "")})
    log.info(json.dumps({"event": "slack.batch", "handled": worker.log[-10:]}))
    return {"batchItemFailures": failures}


def worker_handler(event, _context):
    return work(event or {}, dict(os.environ))
