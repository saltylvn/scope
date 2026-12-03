"""Render a world as Pipedrive API-shaped records (deals, persons, organizations, activities,
deal flow, and the field and type definitions they reference). Field-level fidelity is checked
against the live API in Phase 9."""

from __future__ import annotations

from datetime import datetime

from .world import World

DEAL_TYPE_KEY = "9f3c2a7e5b1d4c8a6e0f2b4d6a8c0e1f3a5b7c9d"
DEAL_TYPE_OPTIONS = {"new": 41, "renewal": 42}
LABEL_OPTIONS = {"customer": 5, "prospect": 6, "lead": 7}
ACT_TYPE = {
    ("call", "outbound"): "call",
    ("call", "inbound"): "inbound_call",
    ("email", "outbound"): "email",
    ("email", "inbound"): "inbound_email",
    ("meeting", "outbound"): "meeting",
    ("meeting", "inbound"): "meeting",
    ("note", "internal"): "task",
    ("task", "internal"): "task",
}


def ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def render(w: World) -> tuple[dict[str, list[dict]], dict]:
    users = {o.id: o for o in w.owners}
    orgs = {o.id: o for o in w.orgs}
    people = {p.id: p for p in w.people}
    first_created = min(o.created_at for o in w.orgs)
    out: dict[str, list[dict]] = {}

    out["users"] = [
        {
            "id": o.id,
            "name": f"{o.first} {o.last}",
            "email": o.email,
            "active_flag": True,
            "created": ts(first_created),
        }
        for o in w.owners
    ]
    out["pipelines"] = [{"id": 1, "name": "Jobs", "active": True, "order_nr": 1}]
    out["stages"] = [
        {"id": i + 1, "name": n, "pipeline_id": 1, "order_nr": i + 1, "active_flag": True}
        for i, n in enumerate(w.profile.stages)
    ]
    out["deal_fields"] = [
        {
            "id": 12045,
            "key": DEAL_TYPE_KEY,
            "name": "Deal type",
            "field_type": "enum",
            "options": [{"id": v, "label": k.capitalize()} for k, v in DEAL_TYPE_OPTIONS.items()],
        }
    ]
    out["organization_fields"] = [
        {
            "id": 4001,
            "key": "label",
            "name": "Label",
            "field_type": "enum",
            "options": [{"id": v, "label": k.capitalize()} for k, v in LABEL_OPTIONS.items()],
        }
    ]
    out["activity_types"] = [
        {
            "id": i + 1,
            "name": name,
            "key_string": key,
            "active_flag": True,
            "is_custom_flag": key.startswith("inbound"),
        }
        for i, (key, name) in enumerate(
            [
                ("call", "Call"),
                ("meeting", "Meeting"),
                ("task", "Task"),
                ("email", "Email"),
                ("inbound_call", "Inbound call"),
                ("inbound_email", "Inbound email"),
            ]
        )
    ]

    out["organizations"] = [
        {
            "id": o.id,
            "name": o.name,
            "label": LABEL_OPTIONS[o.lifecycle],
            "owner_id": {
                "id": o.owner_id,
                "name": f"{users[o.owner_id].first} {users[o.owner_id].last}",
            },
            "add_time": ts(o.created_at),
            "update_time": ts(o.created_at),
            "active_flag": True,
        }
        for o in w.orgs
    ]

    out["persons"] = [
        {
            "id": p.id,
            "name": f"{p.first} {p.last}",
            "first_name": p.first,
            "last_name": p.last,
            "org_id": {"value": p.org_id, "name": orgs[p.org_id].name},
            "owner_id": {"id": orgs[p.org_id].owner_id},
            "email": [{"label": "home", "value": p.email, "primary": True}] if p.email else [],
            "add_time": ts(p.created_at),
            "update_time": ts(p.created_at),
            "active_flag": True,
        }
        for p in w.people
    ]

    flow_id = 0
    out["deal_flow"] = []
    last_stage: dict[int, int] = {}
    for c in sorted(w.stage_changes, key=lambda c: (c.deal_id, c.at)):
        if isinstance(c.stage, str):
            continue  # won/lost is a status change, not a stage change
        flow_id += 1
        new = c.stage + 1
        out["deal_flow"].append(
            {
                "object": "dealChange",
                "timestamp": ts(c.at),
                "data": {
                    "id": flow_id,
                    "item_id": c.deal_id,
                    "field_key": "stage_id",
                    "old_value": str(last_stage[c.deal_id]) if c.deal_id in last_stage else None,
                    "new_value": str(new),
                    "log_time": ts(c.at),
                },
            }
        )
        last_stage[c.deal_id] = new

    out["deals"] = []
    for d in w.deals:
        closed = d.closed_at and ts(d.closed_at)
        out["deals"].append(
            {
                "id": d.id,
                "title": d.name,
                "value": d.amount,
                "currency": "USD",
                "status": d.status,
                "pipeline_id": 1,
                "stage_id": d.stage + 1,
                "user_id": {"id": d.owner_id},
                "org_id": {"value": d.org_id, "name": orgs[d.org_id].name},
                "person_id": {
                    "value": d.person_id,
                    "name": f"{people[d.person_id].first} {people[d.person_id].last}",
                },
                "add_time": ts(d.created_at),
                "expected_close_date": d.close_date.isoformat(),
                "won_time": closed if d.status == "won" else None,
                "lost_time": closed if d.status == "lost" else None,
                "close_time": closed or None,
                DEAL_TYPE_KEY: DEAL_TYPE_OPTIONS[d.deal_type],
            }
        )

    out["activities"] = [
        {
            "id": a.id,
            "type": ACT_TYPE[(a.kind, a.direction)],
            "subject": a.kind.capitalize(),
            "done": True,
            "due_date": a.at.date().isoformat(),
            "due_time": a.at.strftime("%H:%M"),
            "marked_as_done_time": ts(a.at),
            "add_time": ts(a.at),
            "user_id": a.owner_id,
            "person_id": a.person_id,
            "org_id": a.org_id,
            "deal_id": a.deal_id,
        }
        for a in w.acts
    ]

    pl = w.planted
    planted = {
        "stale_deals": sorted(str(i) for i in pl["stale_deals"]),
        "past_due_deals": sorted(str(i) for i in pl["past_due_deals"]),
        "slow_leads": sorted(str(i) for i in pl["slow_leads"]),
        "waiting_leads": sorted(str(i) for i in pl["waiting_leads"]),
        "quiet_client": str(pl["quiet_client"]),
        "drifting_clients": sorted(str(i) for i in pl["drifting_clients"]),
        "missing_email": sorted(str(i) for i in pl["missing_email"]),
        "duplicates": sorted(str(i) for i in pl["duplicates"]),
        "unlinked_activities": pl["unlinked_activities"],
        "dormant": sorted(str(i) for i in pl["dormant"]),
    }
    return out, planted
