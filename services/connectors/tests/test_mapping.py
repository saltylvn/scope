"""Task 1.4: each raw shape maps to the common model; counts and spot values match the seed
generator's ground truth."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from scope_common.model import TABLES, hash_email, to_arrow
from scope_connectors.mapping import CLOSED_LOST, CLOSED_WON, map_company, read_raw
from scope_seed import generate

TODAY = date(2026, 12, 2)
SYNCED = datetime(2026, 12, 2, 6, 0, tzinfo=UTC)
ORGS = {
    "lumen-lark-creative": "hubspot",
    "ridgeline-managed-it": "hubspot",
    "cedar-pine-home": "pipedrive",
}
ACTIVITY_OBJECTS = {"hubspot": ("calls", "emails", "meetings", "notes", "tasks")}


@pytest.fixture(scope="module")
def seeded(tmp_path_factory):
    out = tmp_path_factory.mktemp("seed")
    generate(seed=42, today=TODAY, out=out)
    return out


@pytest.fixture(scope="module")
def mapped(seeded):
    return {org: map_company(seeded / org, SYNCED) for org in ORGS}


def truth(seeded, org):
    return json.loads((seeded / org / "truth.json").read_text())


@pytest.mark.parametrize("org", ORGS)
def test_every_table_is_valid_arrow(mapped, org):
    for table, rows in mapped[org].items():
        assert table in TABLES
        assert to_arrow(table, rows).num_rows == len(rows)


@pytest.mark.parametrize("org", ORGS)
def test_row_counts_match_ground_truth(seeded, mapped, org):
    counts = truth(seeded, org)["counts"]
    t = mapped[org]
    if ORGS[org] == "hubspot":
        assert len(t["companies"]) == counts["companies"]
        assert len(t["contacts"]) == counts["contacts"]
        assert len(t["deals"]) == counts["deals"]
        assert len(t["owners"]) == counts["owners"]
        assert len(t["activities"]) == sum(counts[o] for o in ACTIVITY_OBJECTS["hubspot"])
    else:
        assert len(t["companies"]) == counts["organizations"]
        assert len(t["contacts"]) == counts["persons"]
        assert len(t["deals"]) == counts["deals"]
        assert len(t["owners"]) == counts["users"]
        assert len(t["activities"]) == counts["activities"]


@pytest.mark.parametrize("org", ORGS)
def test_lineage_on_every_row(mapped, org):
    for rows in mapped[org].values():
        for r in rows:
            assert r.org_id == org
            assert r.source_system == ORGS[org]
            assert r.synced_at == SYNCED
            assert r.source_id


@pytest.mark.parametrize("org", ORGS)
def test_ids_are_unique_and_references_resolve(mapped, org):
    t = mapped[org]
    for table in ("companies", "contacts", "deals", "owners", "activities"):
        ids = [r.id for r in t[table]]
        assert len(ids) == len(set(ids)), table
    companies = {c.id for c in t["companies"]}
    owners = {o.id for o in t["owners"]}
    contacts = {c.id for c in t["contacts"]}
    deals = {d.id for d in t["deals"]}
    assert all(c.company_id in companies for c in t["contacts"])
    assert all(d.company_id in companies and d.owner_id in owners for d in t["deals"])
    assert all(c.owner_id in owners for c in t["companies"])
    for a in t["activities"]:
        assert a.company_id in companies
        assert a.owner_id in owners
        assert a.contact_id is None or a.contact_id in contacts
        assert a.deal_id is None or a.deal_id in deals
    assert {h.deal_id for h in t["deal_stage_history"]} == deals


@pytest.mark.parametrize("org", ORGS)
def test_closed_deals_are_normalised(mapped, org):
    history: dict[str, list] = {}
    for h in mapped[org]["deal_stage_history"]:
        history.setdefault(h.deal_id, []).append(h)
    for d in mapped[org]["deals"]:
        hs = sorted(history[d.id], key=lambda h: h.entered_at)
        for prev, nxt in zip(hs, hs[1:], strict=False):
            assert prev.exited_at == nxt.entered_at
        assert hs[-1].exited_at is None
        if d.is_won is None:
            assert d.stage not in (CLOSED_WON, CLOSED_LOST)
            assert d.closed_at is None
            assert hs[-1].stage == d.stage
        else:
            assert d.stage == (CLOSED_WON if d.is_won else CLOSED_LOST)
            assert hs[-1].stage == d.stage
            assert hs[-1].entered_at == d.closed_at


@pytest.mark.parametrize("org", ORGS)
def test_planted_problems_survive_mapping(seeded, mapped, org):
    planted = truth(seeded, org)["planted"]
    t = mapped[org]
    deals = {d.id: d for d in t["deals"]}
    for i in planted["stale_deals"] + planted["past_due_deals"]:
        assert deals[i].is_won is None, "planted deals are open"
    for i in planted["past_due_deals"]:
        assert deals[i].close_date < TODAY
    contacts = {c.id for c in t["contacts"]}
    assert set(planted["slow_leads"] + planted["waiting_leads"]) <= contacts
    customers = {c.id for c in t["companies"] if c.lifecycle == "customer"}
    assert planted["quiet_client"] in customers
    assert set(planted["drifting_clients"]) <= customers


@pytest.mark.parametrize("org", ORGS)
def test_waiting_leads_have_no_outbound_activity(seeded, mapped, org):
    planted = truth(seeded, org)["planted"]
    outbound = {a.contact_id for a in mapped[org]["activities"] if a.direction == "outbound"}
    assert not outbound & set(planted["waiting_leads"])


def test_spot_values_hubspot(seeded, mapped):
    org = "lumen-lark-creative"
    raw = read_raw(seeded / org / "raw" / "hubspot")
    first = raw["deals"][0]
    deal = next(d for d in mapped[org]["deals"] if d.id == first["id"])
    assert deal.amount == Decimal(first["properties"]["amount"])
    assert deal.close_date.isoformat() == first["properties"]["closedate"][:10]
    c = raw["contacts"][0]
    contact = next(x for x in mapped[org]["contacts"] if x.id == c["id"])
    assert contact.email_hash == hash_email(c["properties"]["email"])
    assert contact.source == c["properties"]["hs_analytics_source"]


def test_spot_values_pipedrive(seeded, mapped):
    org = "cedar-pine-home"
    raw = read_raw(seeded / org / "raw" / "pipedrive")
    stages = {s["id"]: s["name"] for s in raw["stages"]}
    for r in raw["deals"]:
        deal = next(d for d in mapped[org]["deals"] if d.id == str(r["id"]))
        assert float(deal.amount) == float(r["value"])
        if r["status"] == "open":
            assert deal.stage == stages[r["stage_id"]]
    types = Counter((a.type, a.direction) for a in mapped[org]["activities"])
    assert types[("email", "inbound")] > 0
    assert set(types) <= {
        ("call", "inbound"),
        ("call", "outbound"),
        ("email", "inbound"),
        ("email", "outbound"),
        ("meeting", "outbound"),
        ("task", "internal"),
    }


def test_unknown_source_is_refused(tmp_path):
    (tmp_path / "acme" / "raw" / "salesforce" / "accounts").mkdir(parents=True)
    with pytest.raises(ValueError, match="no mapper"):
        map_company(tmp_path / "acme", SYNCED)
