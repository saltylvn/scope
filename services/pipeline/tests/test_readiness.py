"""Task 4.6: the AI readiness check scores five areas in SQL and explains every score."""

from __future__ import annotations

import json

import pytest
from pipeline_fixtures import ORGS

from scope_pipeline.readiness import AGENTS, AREAS, CHECKS, READY


def report(demo, org):
    return json.loads((demo / org / "readiness.json").read_text())


def test_each_company_gets_a_different_score(demo):
    scores = {org: report(demo, org)["score"] for org in ORGS}
    assert len(set(scores.values())) == len(ORGS), scores
    # The agency keeps the cleanest CRM; the home-services firm the messiest (seed profiles).
    assert (
        scores["lumen-lark-creative"] > scores["ridgeline-managed-it"] > scores["cedar-pine-home"]
    )


@pytest.mark.parametrize("org", ORGS)
def test_every_score_is_explained_by_its_checks(demo, org):
    r = report(demo, org)
    assert [a["id"] for a in r["areas"]] == list(AREAS)
    assert r["score"] == round(sum(a["score"] for a in r["areas"]) / len(AREAS))
    for area in r["areas"]:
        assert 0 <= area["score"] <= 100
        assert area["score"] == round(
            sum(c["points"] for c in area["checks"]) / len(area["checks"])
        )
        for c in area["checks"]:
            assert c["id"] in CHECKS
            assert "{good}" not in CHECKS[c["id"]].label or str(c["good"]) in c["label"]
            # the points follow from the counts: 100 at 98% passing, 0 at 60%
            rate = c["good"] / c["total"] if c["total"] else 1.0
            assert c["points"] == round(max(0, min(1, (rate - 0.6) / 0.38)) * 100)
            assert (c["fix"] is None) == (c["points"] >= 95)
        if area["score"] < 95:
            assert area["holding_down"]
    assert 1 <= len(r["fixes"]) <= 3
    assert r["summary"].startswith(f"Readiness {r['score']} of 100.")


@pytest.mark.parametrize("org", ORGS)
def test_planted_problems_show_up_in_the_counts(demo, truth, org):
    planted = truth[org]["planted"]
    checks = {c["id"]: c for a in report(demo, org)["areas"] for c in a["checks"]}
    contacts = checks["contacts_with_email"]
    assert contacts["total"] - contacts["good"] >= len(planted["missing_email"])
    unique = checks["unique_contacts"]
    assert unique["total"] - unique["good"] == len(planted["duplicates"])
    touched = checks["companies_touched_this_year"]
    assert touched["total"] - touched["good"] >= len(planted["dormant"])


@pytest.mark.parametrize("org", ORGS)
def test_agents_wait_for_the_areas_they_rely_on(demo, org):
    r = report(demo, org)
    scores = {a["id"]: a["score"] for a in r["areas"]}
    for agent, spec in zip(r["agents"], AGENTS, strict=True):
        assert agent["id"] == spec.id
        assert agent["ready"] == all(scores[a] >= READY for a in spec.needs)
        assert agent["why"].startswith("Safe to switch on" if agent["ready"] else "Not yet")


def test_the_messiest_crm_holds_some_agents_back(demo):
    r = report(demo, "cedar-pine-home")
    assert not all(a["ready"] for a in r["agents"])
    assert all(a["ready"] for a in report(demo, "lumen-lark-creative")["agents"])
