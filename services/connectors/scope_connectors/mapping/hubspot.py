"""HubSpot CRM v3 records → common model."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from scope_common.model import Activity, Company, Contact, Deal, Owner, Row, hash_email

from .rules import CLOSED_LOST, CLOSED_WON, history_rows, utc

LIFECYCLE = {
    "subscriber": "lead",
    "lead": "lead",
    "marketingqualifiedlead": "lead",
    "salesqualifiedlead": "prospect",
    "opportunity": "prospect",
    "customer": "customer",
    "evangelist": "customer",
}
CLOSED_STAGES = {"closedwon": CLOSED_WON, "closedlost": CLOSED_LOST}
ACTIVITY_OBJECTS = {
    "calls": "call",
    "emails": "email",
    "meetings": "meeting",
    "notes": "note",
    "tasks": "task",
}


def _time(s: str | None) -> datetime | None:
    return utc(datetime.fromisoformat(s.replace("Z", "+00:00"))) if s else None


def _day(s: str | None) -> date | None:
    return _time(s).date() if s else None


def _assoc(record: dict, kind: str) -> str | None:
    results = record.get("associations", {}).get(kind, {}).get("results", [])
    return results[0]["id"] if results else None


def _direction(obj: str, props: dict) -> str:
    if obj == "calls":
        return "inbound" if props.get("hs_call_direction") == "INBOUND" else "outbound"
    if obj == "emails":
        return "inbound" if props.get("hs_email_direction") == "INCOMING_EMAIL" else "outbound"
    if obj == "meetings":
        return "outbound"
    return "internal"


def map_objects(
    raw: dict[str, list[dict]], org_id: str, synced_at: datetime
) -> dict[str, list[Row]]:
    def lineage(source_id: str) -> dict:
        return {
            "org_id": org_id,
            "source_system": "hubspot",
            "source_id": source_id,
            "synced_at": synced_at,
        }

    out: dict[str, list[Row]] = {t: [] for t in ("owners", "companies", "contacts", "deals")}
    out["deal_stage_history"] = []
    out["activities"] = []

    for o in raw.get("owners", []):
        teams = o.get("teams") or []
        primary = next((t for t in teams if t.get("primary")), teams[0] if teams else None)
        out["owners"].append(
            Owner(
                **lineage(o["id"]),
                id=o["id"],
                name=" ".join(x for x in (o.get("firstName"), o.get("lastName")) if x),
                email=o.get("email"),
                team=primary["name"] if primary else None,
            )
        )

    for c in raw.get("companies", []):
        p = c["properties"]
        out["companies"].append(
            Company(
                **lineage(c["id"]),
                id=c["id"],
                name=p.get("name") or "",
                owner_id=p.get("hubspot_owner_id"),
                lifecycle=LIFECYCLE.get(p.get("lifecyclestage") or "", "other"),
                created_at=_time(p.get("createdate") or c["createdAt"]),
            )
        )

    for c in raw.get("contacts", []):
        p = c["properties"]
        out["contacts"].append(
            Contact(
                **lineage(c["id"]),
                id=c["id"],
                company_id=_assoc(c, "companies") or p.get("associatedcompanyid"),
                email_hash=hash_email(p["email"]) if p.get("email") else None,
                created_at=_time(p.get("createdate") or c["createdAt"]),
                source=p.get("hs_analytics_source"),
            )
        )

    for d in raw.get("deals", []):
        p = d["properties"]
        history = [
            (CLOSED_STAGES.get(h["value"], h["value"]), _time(h["timestamp"]))
            for h in d.get("propertiesWithHistory", {}).get("dealstage", [])
        ]
        stage = CLOSED_STAGES.get(p["dealstage"], p["dealstage"])
        closed = stage in (CLOSED_WON, CLOSED_LOST)
        closed_at = max((t for s, t in history if s == stage), default=None) if closed else None
        out["deals"].append(
            Deal(
                **lineage(d["id"]),
                id=d["id"],
                company_id=_assoc(d, "companies"),
                owner_id=p.get("hubspot_owner_id"),
                pipeline=p.get("pipeline") or "default",
                stage=stage,
                amount=Decimal(p["amount"]) if p.get("amount") else None,
                close_date=_day(p.get("closedate")),
                created_at=_time(p.get("createdate") or d["createdAt"]),
                closed_at=closed_at,
                is_won=(stage == CLOSED_WON) if closed else None,
                deal_type="renewal" if p.get("dealtype") == "existingbusiness" else "new",
            )
        )
        out["deal_stage_history"].extend(
            history_rows(history, deal_id=d["id"], lineage=lineage(d["id"]))
        )

    for obj, kind in ACTIVITY_OBJECTS.items():
        for a in raw.get(obj, []):
            p = a["properties"]
            out["activities"].append(
                Activity(
                    **lineage(a["id"]),
                    id=a["id"],
                    type=kind,
                    direction=_direction(obj, p),
                    owner_id=p.get("hubspot_owner_id"),
                    contact_id=_assoc(a, "contacts"),
                    company_id=_assoc(a, "companies"),
                    deal_id=_assoc(a, "deals"),
                    occurred_at=_time(p.get("hs_timestamp") or a["createdAt"]),
                )
            )
    out["activities"].sort(key=lambda a: (a.occurred_at, a.id))
    return out
