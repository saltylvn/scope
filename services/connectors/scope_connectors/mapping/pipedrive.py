"""Pipedrive API records → common model.

Pipedrive's API returns times as `YYYY-MM-DD HH:MM:SS` in UTC. Won and lost are a deal
status, not a stage, so the closing history entry is added here from `close_time`.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from scope_common.model import Activity, Company, Contact, Deal, Owner, Row, hash_email

from .rules import CLOSED_LOST, CLOSED_WON, history_rows, utc

ACTIVITY_TYPES = {
    "call": ("call", "outbound"),
    "inbound_call": ("call", "inbound"),
    "email": ("email", "outbound"),
    "inbound_email": ("email", "inbound"),
    "meeting": ("meeting", "outbound"),
    "task": ("task", "internal"),
    "deadline": ("task", "internal"),
    "lunch": ("meeting", "outbound"),
}
LIFECYCLE_LABELS = {"customer": "customer", "prospect": "prospect", "lead": "lead"}
DEAL_TYPE_LABELS = {"new": "new", "renewal": "renewal", "expansion": "expansion"}


def _time(s: str | None) -> datetime | None:
    return utc(datetime.strptime(s, "%Y-%m-%d %H:%M:%S")) if s else None


def _day(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def _ref(v) -> str | None:
    """Pipedrive returns related ids either bare or as {"id"|"value": ...}."""
    if v is None:
        return None
    if isinstance(v, dict):
        v = v.get("value", v.get("id"))
    return None if v is None else str(v)


def _options(fields: list[dict], key: str) -> dict[int, str]:
    for f in fields:
        if f["key"] == key:
            return {o["id"]: o["label"].lower() for o in f.get("options", [])}
    return {}


def _deal_type_key(fields: list[dict]) -> str | None:
    return next((f["key"] for f in fields if f["name"].lower() == "deal type"), None)


def map_objects(
    raw: dict[str, list[dict]], org_id: str, synced_at: datetime
) -> dict[str, list[Row]]:
    def lineage(source_id) -> dict:
        return {
            "org_id": org_id,
            "source_system": "pipedrive",
            "source_id": str(source_id),
            "synced_at": synced_at,
        }

    stages = {s["id"]: s["name"] for s in raw.get("stages", [])}
    pipelines = {p["id"]: p["name"] for p in raw.get("pipelines", [])}
    labels = _options(raw.get("organization_fields", []), "label")
    type_key = _deal_type_key(raw.get("deal_fields", []))
    type_options = _options(raw.get("deal_fields", []), type_key) if type_key else {}
    activity_types = {t["key_string"] for t in raw.get("activity_types", [])}

    out: dict[str, list[Row]] = {
        "owners": [
            Owner(
                **lineage(u["id"]),
                id=str(u["id"]),
                name=u.get("name") or "",
                email=u.get("email"),
                team=None,
            )
            for u in raw.get("users", [])
        ],
        "companies": [
            Company(
                **lineage(o["id"]),
                id=str(o["id"]),
                name=o.get("name") or "",
                owner_id=_ref(o.get("owner_id")),
                lifecycle=LIFECYCLE_LABELS.get(labels.get(o.get("label"), ""), "other"),
                created_at=_time(o["add_time"]),
            )
            for o in raw.get("organizations", [])
        ],
        "contacts": [],
        "deals": [],
        "deal_stage_history": [],
        "activities": [],
    }

    for p in raw.get("persons", []):
        emails = p.get("email") or []
        primary = next((e for e in emails if e.get("primary")), emails[0] if emails else None)
        out["contacts"].append(
            Contact(
                **lineage(p["id"]),
                id=str(p["id"]),
                company_id=_ref(p.get("org_id")),
                email_hash=hash_email(primary["value"])
                if primary and primary.get("value")
                else None,
                created_at=_time(p["add_time"]),
                source=None,
            )
        )

    flows: dict[str, list[tuple[str, datetime]]] = {}
    for f in raw.get("deal_flow", []):
        data = f["data"]
        if data.get("field_key") != "stage_id":
            continue
        stage = stages.get(int(data["new_value"]), data["new_value"])
        flows.setdefault(str(data["item_id"]), []).append((stage, _time(data["log_time"])))

    for d in raw.get("deals", []):
        did = str(d["id"])
        status = d.get("status")
        closed = status in ("won", "lost")
        closed_at = _time(d.get("close_time")) if closed else None
        stage = (
            (CLOSED_WON if status == "won" else CLOSED_LOST)
            if closed
            else stages.get(d["stage_id"], str(d["stage_id"]))
        )
        history = list(flows.get(did, []))
        if closed and closed_at:
            history.append((stage, closed_at))
        value = d.get("value")
        out["deals"].append(
            Deal(
                **lineage(did),
                id=did,
                company_id=_ref(d.get("org_id")),
                owner_id=_ref(d.get("user_id")),
                pipeline=pipelines.get(d.get("pipeline_id"), str(d.get("pipeline_id"))),
                stage=stage,
                amount=Decimal(str(value)) if value is not None else None,
                close_date=_day(d.get("expected_close_date")),
                created_at=_time(d["add_time"]),
                closed_at=closed_at,
                is_won=(status == "won") if closed else None,
                deal_type=DEAL_TYPE_LABELS.get(type_options.get(d.get(type_key)), "new")
                if type_key
                else "new",
            )
        )
        out["deal_stage_history"].extend(history_rows(history, deal_id=did, lineage=lineage(did)))

    for a in raw.get("activities", []):
        if not a.get("done"):
            continue  # planned activities have not happened yet
        key = a.get("type")
        if key not in ACTIVITY_TYPES:
            if key in activity_types:
                kind, direction = "task", "internal"  # an unknown custom type
            else:
                continue
        else:
            kind, direction = ACTIVITY_TYPES[key]
        out["activities"].append(
            Activity(
                **lineage(a["id"]),
                id=str(a["id"]),
                type=kind,
                direction=direction,
                owner_id=_ref(a.get("user_id")),
                contact_id=_ref(a.get("person_id")),
                company_id=_ref(a.get("org_id")),
                deal_id=_ref(a.get("deal_id")),
                occurred_at=_time(a.get("marked_as_done_time") or a["add_time"]),
            )
        )
    out["activities"].sort(key=lambda a: (a.occurred_at, a.id))
    return out
