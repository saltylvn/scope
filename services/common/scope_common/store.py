"""The operational store: one DynamoDB table (build plan 3.2, design 6.4).

Key design (full table in docs/architecture/operational-table.md):

    pk                          sk                               what
    ORG#<org>                   SETTINGS                         org settings
    ORG#<org>                   USER#<sub>                       a person and their role
    ORG#<org>                   CONNECTOR#<name>                 a configured connector
    ORG#<org>                   CURSOR#<connector>#<object>      where the last sync stopped
    ORG#<org>                   GOAL#<period>#<metric>           a target the owner set
    ORG#<org>                   HEALTH#<component>               latest run of each component
    ORG#<org>#RUNS#<yyyy-mm>    <iso time>#<component>           run history, by month
    ORG#<org>#AUDIT#<yyyy-mm>   <iso time>#<id>                  audit log, by month
    ORG#<org>                   ACTION#<id>                      a proposed action (Phase 5)
    ORG#<org>                   INSIGHTS                         the latest insight cards (4.5)
    ORG#<org>                   REVIEW#<week start>              a weekly business review (4.7)
    ORG#<org>                   READINESS                        the latest readiness report (4.6)
      gsi1: gsi1pk = ORG#<org>#ACTIONS#<status>, gsi1sk = <created iso time>

Everything one screen needs sits under one partition key, so each read is a single Query. Run
history and the audit log are split by month so no partition grows without bound. The only
index serves the approval queue ("pending actions, oldest first").
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from boto3.dynamodb.conditions import Key

SCHEMA = json.loads((Path(__file__).with_name("table_schema.json")).read_text())
Role = Literal["owner", "lead", "member"]
ROLES: tuple[Role, ...] = ("owner", "lead", "member")
RunStatus = Literal["running", "succeeded", "failed"]


def create_table(dynamodb: Any, name: str) -> Any:
    """Create the table exactly as the CDK stack does. For tests and DynamoDB Local only."""
    s = SCHEMA
    ix = s["index"]
    return dynamodb.create_table(
        TableName=name,
        KeySchema=[
            {"AttributeName": s["partitionKey"], "KeyType": "HASH"},
            {"AttributeName": s["sortKey"], "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": a, "AttributeType": "S"}
            for a in (s["partitionKey"], s["sortKey"], ix["partitionKey"], ix["sortKey"])
        ],
        BillingMode="PROVISIONED",
        ProvisionedThroughput={
            "ReadCapacityUnits": s["readCapacity"],
            "WriteCapacityUnits": s["writeCapacity"],
        },
        GlobalSecondaryIndexes=[
            {
                "IndexName": ix["name"],
                "KeySchema": [
                    {"AttributeName": ix["partitionKey"], "KeyType": "HASH"},
                    {"AttributeName": ix["sortKey"], "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
                "ProvisionedThroughput": {
                    "ReadCapacityUnits": ix["readCapacity"],
                    "WriteCapacityUnits": ix["writeCapacity"],
                },
            }
        ],
    )


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(t: datetime) -> str:
    if t.tzinfo is None:
        raise ValueError("times must be timezone-aware")
    return t.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _plain(value: Any) -> Any:
    """DynamoDB returns numbers as Decimal; hand callers ints and floats."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _dynamo(value: Any) -> Any:
    """DynamoDB takes Decimal, not float."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _dynamo(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_dynamo(v) for v in value]
    return value


def _strip(item: dict[str, Any]) -> dict[str, Any]:
    return _plain({k: v for k, v in item.items() if k not in ("pk", "sk", "gsi1pk", "gsi1sk")})


class OpsStore:
    """Access patterns for one org. Every method is one GetItem, PutItem, or Query."""

    def __init__(self, table: Any, org_id: str):
        if not org_id or "#" in org_id:
            raise ValueError(f"bad org id {org_id!r}")
        self.table = table
        self.org = org_id
        self._pk = f"ORG#{org_id}"

    # ---------------------------------------------------------------- helpers

    def _put(self, item: dict[str, Any], **kwargs: Any) -> None:
        self.table.put_item(Item=_dynamo(item), **kwargs)

    def _get(self, sk: str) -> dict[str, Any] | None:
        item = self.table.get_item(Key={"pk": self._pk, "sk": sk}).get("Item")
        return _strip(item) if item else None

    def _query_prefix(
        self, prefix: str, pk: str | None = None, newest_first=False, limit: int | None = None
    ) -> list[dict]:
        out: list[dict] = []
        condition = Key("pk").eq(pk or self._pk)
        if prefix:
            condition = condition & Key("sk").begins_with(prefix)
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": condition,
            "ScanIndexForward": not newest_first,
        }
        while True:
            if limit is not None:
                kwargs["Limit"] = limit - len(out)
            page = self.table.query(**kwargs)
            out += [_strip(i) for i in page["Items"]]
            if "LastEvaluatedKey" not in page or (limit is not None and len(out) >= limit):
                return out
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    # ---------------------------------------------------------------- settings

    def put_settings(self, settings: dict[str, Any]) -> None:
        self._put({"pk": self._pk, "sk": "SETTINGS", **settings})

    def settings(self) -> dict[str, Any]:
        return self._get("SETTINGS") or {}

    # ---------------------------------------------------------------- people

    def put_user(self, sub: str, email: str, role: Role) -> None:
        if role not in ROLES:
            raise ValueError(f"unknown role {role!r}")
        self._put({"pk": self._pk, "sk": f"USER#{sub}", "sub": sub, "email": email, "role": role})

    def user(self, sub: str) -> dict[str, Any] | None:
        return self._get(f"USER#{sub}")

    def users(self) -> list[dict[str, Any]]:
        return self._query_prefix("USER#")

    # ---------------------------------------------------------------- connectors

    def put_connector(self, name: str, config: dict[str, Any]) -> None:
        self._put({"pk": self._pk, "sk": f"CONNECTOR#{name}", "name": name, **config})

    def connectors(self) -> list[dict[str, Any]]:
        return self._query_prefix("CONNECTOR#")

    # ---------------------------------------------------------------- sync cursors

    def cursor(self, connector: str, obj: str) -> str | None:
        item = self._get(f"CURSOR#{connector}#{obj}")
        return item["cursor"] if item else None

    def put_cursor(self, connector: str, obj: str, cursor: str | None) -> None:
        self._put(
            {
                "pk": self._pk,
                "sk": f"CURSOR#{connector}#{obj}",
                "cursor": cursor,
                "updated_at": _iso(_now()),
            }
        )

    # ---------------------------------------------------------------- goals

    def put_goal(self, period: str, metric: str, target: float, owner_id: str | None = None):
        self._put(
            {
                "pk": self._pk,
                "sk": f"GOAL#{period}#{metric}",
                "period": period,
                "metric": metric,
                "target": Decimal(str(target)),
                "owner_id": owner_id,
            }
        )

    def goals(self, period: str | None = None) -> list[dict[str, Any]]:
        return self._query_prefix(f"GOAL#{period}#" if period else "GOAL#")

    # ---------------------------------------------------------------- runs and health

    def record_run(
        self,
        component: str,
        status: RunStatus,
        started_at: datetime,
        finished_at: datetime | None = None,
        detail: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append to the month's run history and replace the component's latest health."""
        run = {
            "component": component,
            "status": status,
            "started_at": _iso(started_at),
            "finished_at": _iso(finished_at) if finished_at else None,
            "detail": detail or {},
        }
        month = started_at.astimezone(UTC).strftime("%Y-%m")
        self._put(
            {
                "pk": f"{self._pk}#RUNS#{month}",
                "sk": f"{run['started_at']}#{component}",
                **run,
            }
        )
        self._put({"pk": self._pk, "sk": f"HEALTH#{component}", **run})
        return run

    def health(self) -> list[dict[str, Any]]:
        return self._query_prefix("HEALTH#")

    def runs(self, month: str, newest_first: bool = True) -> list[dict[str, Any]]:
        return self._query_prefix("", pk=f"{self._pk}#RUNS#{month}", newest_first=newest_first)

    # ---------------------------------------------------------------- insights and reviews

    def put_insights(self, as_of: str, cards: list[dict[str, Any]]) -> None:
        """The pipeline's latest insight cards (4.5), replaced as a whole each run."""
        self._put({"pk": self._pk, "sk": "INSIGHTS", "as_of": as_of, "cards": cards})

    def insights(self) -> dict[str, Any] | None:
        return self._get("INSIGHTS")

    def put_review(self, review: dict[str, Any]) -> None:
        """A weekly review (4.7), keyed by the Monday it starts. A rerun replaces it, so the
        Phase 5 narrative is written by updating the same item."""
        self._put({"pk": self._pk, "sk": f"REVIEW#{review['week_start']}", **review})

    def reviews(self, limit: int = 4) -> list[dict[str, Any]]:
        """The latest reviews, newest first."""
        return self._query_prefix("REVIEW#", newest_first=True, limit=limit)

    def put_readiness(self, report: dict[str, Any]) -> None:
        """The latest AI readiness report (4.6), replaced as a whole each run. The Readiness
        screen and the Phase 6 MCP tool `get_readiness_report` read it."""
        self._put({"pk": self._pk, "sk": "READINESS", **report})

    def readiness(self) -> dict[str, Any] | None:
        return self._get("READINESS")

    # ---------------------------------------------------------------- audit log

    def audit(self, event: str, actor: str, detail: dict[str, Any] | None = None) -> str:
        at = _now()
        event_id = uuid.uuid4().hex
        self._put(
            {
                "pk": f"{self._pk}#AUDIT#{at.strftime('%Y-%m')}",
                "sk": f"{_iso(at)}#{event_id}",
                "event": event,
                "actor": actor,
                "at": _iso(at),
                "detail": detail or {},
            },
            ConditionExpression="attribute_not_exists(pk)",
        )
        return event_id

    def audit_log(self, month: str) -> list[dict[str, Any]]:
        return self._query_prefix("", pk=f"{self._pk}#AUDIT#{month}", newest_first=True)

    # ---------------------------------------------------------------- actions (Phase 5 seam)

    def put_action(
        self,
        action_id: str,
        status: str,
        created_at: datetime,
        body: dict,
        expected_status: str | None = None,
        create: bool = False,
    ) -> None:
        """Write an action. With `expected_status`, the write happens only if the stored action
        is still in that status, so two people deciding at once cannot both win (5.5). With
        `create`, the write fails if the id is already taken."""
        kwargs: dict[str, Any] = {}
        if expected_status is not None:
            kwargs = {
                "ConditionExpression": "#s = :expected",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": {":expected": expected_status},
            }
        elif create:
            kwargs = {"ConditionExpression": "attribute_not_exists(pk)"}
        self._put(
            {
                "pk": self._pk,
                "sk": f"ACTION#{action_id}",
                "gsi1pk": f"{self._pk}#ACTIONS#{status}",
                "gsi1sk": _iso(created_at),
                "id": action_id,
                "status": status,
                **body,
            },
            **kwargs,
        )

    def action(self, action_id: str) -> dict[str, Any] | None:
        return self._get(f"ACTION#{action_id}")

    def actions(self, status: str) -> list[dict[str, Any]]:
        """Actions in one status, oldest first: the approval queue."""
        out: list[dict] = []
        kwargs: dict[str, Any] = {
            "IndexName": SCHEMA["index"]["name"],
            "KeyConditionExpression": Key("gsi1pk").eq(f"{self._pk}#ACTIONS#{status}"),
        }
        while True:
            page = self.table.query(**kwargs)
            out += [_strip(i) for i in page["Items"]]
            if "LastEvaluatedKey" not in page:
                return out
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
