"""Render a world as HubSpot CRM v3-shaped records (objects API with associations and
`propertiesWithHistory`). Shapes follow HubSpot's public API; field-level fidelity is checked
against the live API in Phase 9."""

from __future__ import annotations

from datetime import date, datetime

from .world import World

LIFECYCLE = {"lead": "lead", "prospect": "opportunity", "customer": "customer"}
ACT_OBJECT = {
    "call": "calls",
    "email": "emails",
    "meeting": "meetings",
    "note": "notes",
    "task": "tasks",
}


def ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def day(d: date) -> str:
    return f"{d.isoformat()}T00:00:00.000Z"


def owner_id(n: int) -> str:
    return str(51_000_000 + n)


def company_id(n: int) -> str:
    return str(18_000_000_000 + n)


def contact_id(n: int) -> str:
    return str(301 + n * 3)


def deal_id(n: int) -> str:
    return str(9_400_000_000 + n)


def act_id(n: int) -> str:
    return str(62_000_000_000 + n)


def assoc(kind: str, ids: list[str], label: str) -> dict:
    return {kind: {"results": [{"id": i, "type": label} for i in ids]}} if ids else {}


def record(rid: str, created: datetime, props: dict, **extra) -> dict:
    return {
        "id": rid,
        "properties": {k: v for k, v in props.items()},
        "createdAt": ts(created),
        "updatedAt": ts(created),
        "archived": False,
        **extra,
    }


def render(w: World) -> tuple[dict[str, list[dict]], dict]:
    stages = w.profile.stages
    out: dict[str, list[dict]] = {
        k: [] for k in ("owners", "companies", "contacts", "deals", *ACT_OBJECT.values())
    }
    first_created = min(o.created_at for o in w.orgs)

    for o in w.owners:
        out["owners"].append(
            {
                "id": owner_id(o.id),
                "email": o.email,
                "firstName": o.first,
                "lastName": o.last,
                "userId": 7_000_000 + o.id,
                "archived": False,
                "teams": [{"id": str(400 + (o.team == "Sales")), "name": o.team, "primary": True}],
                "createdAt": ts(first_created),
                "updatedAt": ts(first_created),
            }
        )

    for org in w.orgs:
        out["companies"].append(
            record(
                company_id(org.id),
                org.created_at,
                {
                    "name": org.name,
                    "domain": org.domain,
                    "lifecyclestage": LIFECYCLE[org.lifecycle],
                    "hubspot_owner_id": owner_id(org.owner_id),
                    "createdate": ts(org.created_at),
                },
            )
        )

    for p in w.people:
        out["contacts"].append(
            record(
                contact_id(p.id),
                p.created_at,
                {
                    "email": p.email,
                    "firstname": p.first,
                    "lastname": p.last,
                    "createdate": ts(p.created_at),
                    "hs_analytics_source": p.source,
                    "associatedcompanyid": company_id(p.org_id),
                },
                associations=assoc("companies", [company_id(p.org_id)], "contact_to_company"),
            )
        )

    changes: dict[int, list] = {}
    for c in w.stage_changes:
        changes.setdefault(c.deal_id, []).append(c)
    for d in w.deals:
        history = []
        for c in sorted(changes[d.id], key=lambda c: c.at, reverse=True):
            value = (
                {"won": "closedwon", "lost": "closedlost"}.get(c.stage)
                if isinstance(c.stage, str)
                else stages[c.stage]
            )
            history.append({"value": value, "timestamp": ts(c.at), "sourceType": "CRM_UI"})
        closed = d.status != "open"
        out["deals"].append(
            record(
                deal_id(d.id),
                d.created_at,
                {
                    "dealname": d.name,
                    "amount": str(d.amount),
                    "pipeline": "default",
                    "dealstage": history[0]["value"],
                    "closedate": day(d.close_date),
                    "createdate": ts(d.created_at),
                    "hubspot_owner_id": owner_id(d.owner_id),
                    "dealtype": "existingbusiness" if d.deal_type == "renewal" else "newbusiness",
                    "hs_is_closed": str(closed).lower(),
                    "hs_is_closed_won": str(d.status == "won").lower(),
                },
                propertiesWithHistory={"dealstage": history},
                associations={
                    **assoc("companies", [company_id(d.org_id)], "deal_to_company"),
                    **assoc("contacts", [contact_id(d.person_id)], "deal_to_contact"),
                },
            )
        )

    for a in w.acts:
        obj = ACT_OBJECT[a.kind]
        props = {"hs_timestamp": ts(a.at), "hubspot_owner_id": owner_id(a.owner_id)}
        if a.kind == "call":
            props["hs_call_direction"] = "INBOUND" if a.direction == "inbound" else "OUTBOUND"
            props["hs_call_status"] = "COMPLETED"
        elif a.kind == "email":
            props["hs_email_direction"] = "INCOMING_EMAIL" if a.direction == "inbound" else "EMAIL"
        elif a.kind == "meeting":
            props["hs_meeting_outcome"] = "COMPLETED"
            props["hs_meeting_start_time"] = ts(a.at)
        elif a.kind == "task":
            props["hs_task_status"] = "COMPLETED"
        single = obj[:-1]
        associations = {
            **assoc(
                "contacts", [contact_id(a.person_id)] if a.person_id else [], f"{single}_to_contact"
            ),
            **assoc("companies", [company_id(a.org_id)], f"{single}_to_company"),
            **assoc("deals", [deal_id(a.deal_id)] if a.deal_id else [], f"{single}_to_deal"),
        }
        out[obj].append(record(act_id(a.id), a.at, props, associations=associations))

    pl = w.planted
    planted = {
        "stale_deals": sorted(deal_id(i) for i in pl["stale_deals"]),
        "past_due_deals": sorted(deal_id(i) for i in pl["past_due_deals"]),
        "slow_leads": sorted(contact_id(i) for i in pl["slow_leads"]),
        "waiting_leads": sorted(contact_id(i) for i in pl["waiting_leads"]),
        "quiet_client": company_id(pl["quiet_client"]),
        "drifting_clients": sorted(company_id(i) for i in pl["drifting_clients"]),
        "missing_email": sorted(contact_id(i) for i in pl["missing_email"]),
        "duplicates": sorted(contact_id(i) for i in pl["duplicates"]),
        "unlinked_activities": pl["unlinked_activities"],
        "dormant": sorted(company_id(i) for i in pl["dormant"]),
    }
    return out, planted
