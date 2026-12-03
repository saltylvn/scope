"""Acceptance tests for the seed generator (build plan 1.2).

The planted problems are found independently from the raw files, the way an analyst
would, and then compared with the generator's ground truth.
"""

import filecmp
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from conftest import SEED, TODAY, now_utc, read, truth
from scope_seed import generate

COMPANIES = {
    "lumen-lark-creative": "hubspot",
    "ridgeline-managed-it": "hubspot",
    "cedar-pine-home": "pipedrive",
}
HUBSPOT_OBJECTS = [
    "owners",
    "companies",
    "contacts",
    "deals",
    "calls",
    "emails",
    "meetings",
    "notes",
    "tasks",
]
PIPEDRIVE_OBJECTS = [
    "users",
    "organizations",
    "persons",
    "pipelines",
    "stages",
    "deal_fields",
    "organization_fields",
    "activity_types",
    "deals",
    "deal_flow",
    "activities",
]


def hs_time(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def pd_time(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)


# ---------- normalise raw files into simple facts, independently of the generator ----------


def assoc_ids(assoc, kind):
    return [a["id"] for a in assoc.get(kind, {}).get("results", [])]


def hubspot_facts(d):
    deals = read(d, "hubspot", "deals")
    acts = []
    for obj in ["calls", "emails", "meetings", "notes", "tasks"]:
        for r in read(d, "hubspot", obj):
            p = r["properties"]
            if obj == "calls":
                kind = "inbound" if p["hs_call_direction"] == "INBOUND" else "outbound"
            elif obj == "emails":
                kind = "inbound" if p["hs_email_direction"] == "INCOMING_EMAIL" else "outbound"
            elif obj == "meetings":
                kind = "meeting"
            else:
                kind = "internal"
            assoc = r.get("associations", {})
            acts.append(
                {
                    "at": hs_time(p["hs_timestamp"]),
                    "kind": kind,
                    "contacts": assoc_ids(assoc, "contacts"),
                    "companies": assoc_ids(assoc, "companies"),
                    "deals": assoc_ids(assoc, "deals"),
                }
            )
    open_deals = {}
    for r in deals:
        p = r["properties"]
        if p["hs_is_closed"] == "true":
            continue
        history = r["propertiesWithHistory"]["dealstage"]
        open_deals[r["id"]] = {
            "close": date.fromisoformat(p["closedate"][:10]),
            "last_stage": max(hs_time(h["timestamp"]) for h in history),
            "company": r["associations"]["companies"]["results"][0]["id"],
            "renewal": p["dealtype"] == "existingbusiness",
        }
    contacts = {
        r["id"]: hs_time(r["properties"]["createdate"]) for r in read(d, "hubspot", "contacts")
    }
    customers = {
        r["id"]
        for r in read(d, "hubspot", "companies")
        if r["properties"]["lifecyclestage"] == "customer"
    }
    return open_deals, acts, contacts, customers


def pipedrive_facts(d):
    types = {t["key_string"]: t for t in read(d, "pipedrive", "activity_types")}
    acts = []
    for a in read(d, "pipedrive", "activities"):
        key = a["type"]
        kind = {
            "call": "outbound",
            "email": "outbound",
            "meeting": "meeting",
            "task": "internal",
            "inbound_call": "inbound",
            "inbound_email": "inbound",
        }[key]
        assert key in types
        acts.append(
            {
                "at": pd_time(a["marked_as_done_time"]),
                "kind": kind,
                "contacts": [str(a["person_id"])] if a["person_id"] else [],
                "companies": [str(a["org_id"])] if a["org_id"] else [],
                "deals": [str(a["deal_id"])] if a["deal_id"] else [],
            }
        )
    flow = {}
    for f in read(d, "pipedrive", "deal_flow"):
        flow.setdefault(str(f["data"]["item_id"]), []).append(pd_time(f["data"]["log_time"]))
    field = next(f for f in read(d, "pipedrive", "deal_fields") if f["name"] == "Deal type")
    renewal_opt = next(o["id"] for o in field["options"] if o["label"] == "Renewal")
    open_deals = {}
    for r in read(d, "pipedrive", "deals"):
        if r["status"] != "open":
            continue
        open_deals[str(r["id"])] = {
            "close": date.fromisoformat(r["expected_close_date"]),
            "last_stage": max(flow[str(r["id"])]),
            "company": str(r["org_id"]["value"]),
            "renewal": str(r[field["key"]]) == str(renewal_opt),
        }
    contacts = {str(r["id"]): pd_time(r["add_time"]) for r in read(d, "pipedrive", "persons")}
    label = next(f for f in read(d, "pipedrive", "organization_fields") if f["key"] == "label")
    customer = next(o["id"] for o in label["options"] if o["label"] == "Customer")
    customers = {
        str(r["id"]) for r in read(d, "pipedrive", "organizations") if r["label"] == customer
    }
    return open_deals, acts, contacts, customers


def facts(d, source):
    return hubspot_facts(d) if source == "hubspot" else pipedrive_facts(d)


# ------------------------------------------- tests -------------------------------------------


def test_three_companies_with_their_crm_shapes(seeded):
    for org, source in COMPANIES.items():
        objects = HUBSPOT_OBJECTS if source == "hubspot" else PIPEDRIVE_OBJECTS
        for obj in objects:
            assert read(seeded / org, source, obj), (org, obj)
        assert truth(seeded / org)["source_system"] == source


def test_same_seed_gives_identical_output(seeded, tmp_path):
    generate(seed=SEED, today=TODAY, out=tmp_path)
    cmp = filecmp.dircmp(seeded, tmp_path)

    def same(c):
        assert not c.left_only and not c.right_only and not c.diff_files, c.report()
        for sub in c.subdirs.values():
            same(sub)

    same(cmp)


def test_different_seed_gives_different_output(seeded, tmp_path):
    generate(seed=SEED + 1, today=TODAY, out=tmp_path)
    a = (seeded / "lumen-lark-creative" / "truth.json").read_text()
    b = (tmp_path / "lumen-lark-creative" / "truth.json").read_text()
    assert a != b


@pytest.mark.parametrize("today", [TODAY, date(2027, 6, 15)])
def test_dates_are_relative_to_today(tmp_path, today):
    generate(seed=SEED, today=today, out=tmp_path)
    end = datetime.combine(today, datetime.min.time(), tzinfo=UTC) + timedelta(days=1)
    for org, source in COMPANIES.items():
        _, acts, _, _ = facts(tmp_path / org, source)
        latest = max(a["at"] for a in acts)
        earliest = min(a["at"] for a in acts)
        assert end - timedelta(days=3) <= latest <= end, org
        assert earliest >= end - timedelta(days=800), org


@pytest.mark.parametrize(("org", "source"), COMPANIES.items())
def test_stale_deals_are_planted(seeded, org, source):
    open_deals, acts, _, _ = facts(seeded / org, source)
    cutoff = now_utc() - timedelta(days=30)
    stale = set()
    for deal_id, d in open_deals.items():
        last_act = max((a["at"] for a in acts if deal_id in a["deals"]), default=None)
        if d["last_stage"] < cutoff and (last_act is None or last_act < cutoff):
            stale.add(deal_id)
    planted = set(truth(seeded / org)["planted"]["stale_deals"])
    assert len(planted) >= 3
    assert stale == planted


@pytest.mark.parametrize(("org", "source"), COMPANIES.items())
def test_past_due_deals_are_planted(seeded, org, source):
    open_deals, _, _, _ = facts(seeded / org, source)
    past_due = {k for k, d in open_deals.items() if d["close"] < TODAY}
    planted = set(truth(seeded / org)["planted"]["past_due_deals"])
    assert len(planted) >= 2
    assert past_due == planted


@pytest.mark.parametrize(("org", "source"), COMPANIES.items())
def test_slow_and_waiting_leads_are_planted(seeded, org, source):
    _, acts, contacts, _ = facts(seeded / org, source)
    window = now_utc() - timedelta(days=21)
    slow, waiting = set(), set()
    for cid, created in contacts.items():
        if created < window:
            continue
        first = min(
            (a["at"] for a in acts if cid in a["contacts"] and a["kind"] == "outbound"),
            default=None,
        )
        if first is None:
            waiting.add(cid)
        elif first - created > timedelta(hours=2):
            slow.add(cid)
    t = truth(seeded / org)["planted"]
    assert len(t["slow_leads"]) >= 3 and len(t["waiting_leads"]) >= 2
    assert slow == set(t["slow_leads"])
    assert waiting == set(t["waiting_leads"])
    recent = [c for c, created in contacts.items() if created >= window]
    assert len(recent) > len(slow) + len(waiting), "needs some fast responses for contrast"


@pytest.mark.parametrize(("org", "source"), COMPANIES.items())
def test_one_client_goes_quiet_before_a_renewal(seeded, org, source):
    open_deals, acts, _, customers = facts(seeded / org, source)
    two_way = {}
    for a in acts:
        if a["kind"] in ("inbound", "meeting"):
            for c in a["companies"]:
                two_way[c] = max(two_way.get(c, a["at"]), a["at"])
    quiet = {
        c
        for c in customers
        if now_utc() - two_way.get(c, datetime.min.replace(tzinfo=UTC)) > timedelta(days=45)
    }
    planted = truth(seeded / org)["planted"]["quiet_client"]
    assert quiet == {planted}
    # we kept emailing them
    assert any(
        a["kind"] == "outbound"
        and planted in a["companies"]
        and now_utc() - a["at"] < timedelta(days=14)
        for a in acts
    )
    # and a renewal is coming up
    assert any(
        d["company"] == planted and d["renewal"] and 0 <= (d["close"] - TODAY).days <= 45
        for d in open_deals.values()
    )


def test_contact_emails_are_fictional(seeded):
    for org, source in COMPANIES.items():
        if source == "hubspot":
            emails = [r["properties"]["email"] for r in read(seeded / org, "hubspot", "contacts")]
        else:
            emails = [
                e["value"] for r in read(seeded / org, "pipedrive", "persons") for e in r["email"]
            ]
        emails = [e for e in emails if e is not None]  # some older contacts have none (4.6)
        assert emails and all(e.endswith(".example") for e in emails), org


def test_data_quality_problems_differ_by_company(seeded):
    """Task 4.6: each company has its own share of missing emails, duplicates, unlinked activity
    and untouched companies, so the readiness check gives each a different score."""
    planted = {
        org: json.loads((seeded / org / "truth.json").read_text())["planted"] for org in COMPANIES
    }
    sizes = {
        org: (
            len(p["missing_email"]),
            len(p["duplicates"]),
            p["unlinked_activities"],
            len(p["dormant"]),
        )
        for org, p in planted.items()
    }
    assert len(set(sizes.values())) == len(COMPANIES)
    for org, (missing, dupes, unlinked, dormant) in sizes.items():
        assert missing and dupes and unlinked and dormant, org


@pytest.mark.parametrize("seed", [1, 3, 35, 99])
@pytest.mark.parametrize("today", [date(2026, 2, 28), date(2026, 12, 2), date(2027, 7, 4)])
def test_generator_succeeds_across_seeds_and_dates(tmp_path, seed, today):
    manifest = generate(seed=seed, today=today, out=tmp_path)
    assert [c["org_id"] for c in manifest] == list(COMPANIES)
