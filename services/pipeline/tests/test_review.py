"""Task 4.7: the weekly review lists the top changes week over week."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from pipeline_fixtures import ORGS, con_for

from scope_pipeline.review import AVERAGE_WEEKS, MEASURES, review_week, weekly_reviews


def rows(**override):
    """Twelve steady weeks; `override` sets the last week's values."""
    base = {m.column: 10.0 for m in MEASURES}
    base |= {"pipeline_created_amount": 50_000.0, "won_amount": 20_000.0}
    base |= {"leads_in_target_rate": 0.8, "median_response_minutes": 30.0}
    base |= {"clients_went_quiet": 0.0}
    out = [{"week": date(2026, 9, 7) + timedelta(weeks=i), **base} for i in range(12)]
    out[-1] = {**out[-1], **override}
    return out


def test_a_steady_week_has_no_top_changes():
    review = review_week(rows(), 11)
    assert review["top"] == []
    assert review["summary"].startswith("A steady week")
    assert review["week_start"] == "2026-11-23" and review["week_end"] == "2026-11-29"


def test_top_changes_are_ranked_by_how_far_they_moved_from_the_average():
    review = review_week(
        rows(pipeline_created_amount=100_000.0, deals_lost=13.0, clients_went_quiet=2.0), 11
    )
    top = [(c["measure"], c["direction"], c["tone"]) for c in review["top"]]
    assert top == [
        ("clients_went_quiet", "up", "bad"),  # 2 against a floor of 1: score 2
        ("pipeline_created_amount", "up", "good"),  # +100%: score 1
        ("deals_lost", "up", "bad"),  # +30%: score 0.3
    ]
    pipeline = review["top"][1]
    assert pipeline["headline"] == (
        "Pipeline created: $100,000, up 100% on the 8-week average of $50,000 (last week $50,000)"
    )


def test_lower_is_better_measures_read_as_good_when_they_fall():
    review = review_week(rows(median_response_minutes=10.0), 11)
    [change] = review["top"]
    assert (change["measure"], change["direction"], change["tone"]) == (
        "median_response_minutes",
        "down",
        "good",
    )


def test_a_week_needs_eight_weeks_of_history():
    with pytest.raises(ValueError, match="fewer than 8"):
        review_week(rows(), AVERAGE_WEEKS - 1)


@pytest.mark.parametrize("org", ORGS)
def test_demo_reviews_match_the_weekly_mart(demo, org):
    reviews = json.loads((demo / org / "reviews.json").read_text())
    assert len(reviews) == 4
    assert [r["week_start"] for r in reviews] == sorted(
        (r["week_start"] for r in reviews), reverse=True
    )
    con = con_for(demo, org)
    weeks = con.execute("SELECT week, pipeline_created_amount FROM weekly ORDER BY week").fetchall()
    latest = reviews[0]
    assert latest["week_start"] == weeks[-1][0].isoformat()
    created = next(m for m in latest["measures"] if m["measure"] == "pipeline_created_amount")
    assert created["value"] == pytest.approx(weeks[-1][1])
    assert created["previous"] == pytest.approx(weeks[-2][1])
    assert created["average"] == pytest.approx(sum(w[1] for w in weeks[-9:-1]) / 8, abs=0.01)
    scores = [c["score"] for c in latest["top"]]
    assert scores == sorted(scores, reverse=True)
    assert all(c["score"] >= 0.25 for c in latest["top"])


def test_reviews_differ_between_companies(demo):
    latest = [
        tuple(c["measure"] for c in json.loads((demo / o / "reviews.json").read_text())[0]["top"])
        for o in ORGS
    ]
    assert len(set(latest)) > 1


def test_weekly_reviews_reads_newest_first(demo):
    reviews = weekly_reviews(con_for(demo, ORGS[0]), count=2)
    assert len(reviews) == 2
    assert reviews[0]["week_start"] > reviews[1]["week_start"]
