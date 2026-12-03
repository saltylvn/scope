"""The common model (design 6.1).

Every connector maps its CRM onto these seven tables. Nothing downstream knows which CRM the
data came from. Each model is also the Parquet schema for its table in `curated/`.
"""

from __future__ import annotations

import hashlib
import types
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Union, get_args, get_origin

import pyarrow as pa
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)]
EmailHash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]

Lifecycle = Literal["lead", "prospect", "customer", "former_customer", "other"]
ActivityType = Literal["call", "email", "meeting", "note", "task"]
Direction = Literal["inbound", "outbound", "internal"]
DealType = Literal["new", "renewal", "expansion"]
SourceSystem = Literal["hubspot", "pipedrive", "fixture", "scope"]


def hash_email(email: str) -> str:
    """SHA-256 of a trimmed, lower-cased address. Contact emails are stored only as this hash."""
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


class Row(BaseModel):
    """Lineage columns carried by every row."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    source_system: SourceSystem
    source_id: str
    synced_at: AwareDatetime


class Company(Row):
    id: str
    name: str
    owner_id: str | None
    lifecycle: Lifecycle
    created_at: AwareDatetime


class Contact(Row):
    id: str
    company_id: str | None
    email_hash: EmailHash | None
    created_at: AwareDatetime
    source: str | None


class Deal(Row):
    id: str
    company_id: str | None
    owner_id: str | None
    pipeline: str
    stage: str
    amount: Money | None
    close_date: date | None
    created_at: AwareDatetime
    closed_at: AwareDatetime | None
    is_won: bool | None
    deal_type: DealType


class DealStageHistory(Row):
    deal_id: str
    stage: str
    entered_at: AwareDatetime
    exited_at: AwareDatetime | None


class Activity(Row):
    id: str
    type: ActivityType
    direction: Direction
    owner_id: str | None
    contact_id: str | None
    company_id: str | None
    deal_id: str | None
    occurred_at: AwareDatetime


class Owner(Row):
    id: str
    name: str
    email: str | None
    team: str | None


class Goal(Row):
    period: str
    metric: str
    target: Money
    owner_id: str | None


TABLES: dict[str, type[Row]] = {
    "companies": Company,
    "contacts": Contact,
    "deals": Deal,
    "deal_stage_history": DealStageHistory,
    "activities": Activity,
    "owners": Owner,
    "goals": Goal,
}

_SCALARS: dict[Any, pa.DataType] = {
    str: pa.string(),
    bool: pa.bool_(),
    date: pa.date32(),
    datetime: pa.timestamp("us", tz="UTC"),
    Decimal: pa.decimal128(18, 2),
}


def _arrow_type(annotation: Any) -> tuple[pa.DataType, bool]:
    """Map a field annotation to (Arrow type, nullable)."""
    nullable = False
    if get_origin(annotation) in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        nullable = len(args) < len(get_args(annotation))
        (annotation,) = args
    while get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]
    if annotation is AwareDatetime:
        annotation = datetime
    if get_origin(annotation) is Literal:
        annotation = str
    return _SCALARS[annotation], nullable


def arrow_schema(table: str) -> pa.Schema:
    fields = []
    for name, info in TABLES[table].model_fields.items():
        dtype, nullable = _arrow_type(info.annotation)
        fields.append(pa.field(name, dtype, nullable=nullable))
    return pa.schema(fields)


def to_arrow(table: str, rows: list[Row]) -> pa.Table:
    expected = TABLES[table]
    if any(type(r) is not expected for r in rows):
        raise TypeError(f"all rows must be {expected.__name__}")
    return pa.Table.from_pylist([r.model_dump() for r in rows], schema=arrow_schema(table))
