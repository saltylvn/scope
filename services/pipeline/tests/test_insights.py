"""Task 4.5: insight cards written by the pipeline; numbers come from the metrics."""

from __future__ import annotations

import json

import pytest
from pipeline_fixtures import ORGS

from scope_pipeline.metrics import load


@pytest.mark.parametrize("org", ORGS)
def test_cards_carry_the_metric_values_and_a_next_step(demo, truth, org):
    insights = json.loads((demo / org / "insights.json").read_text())
    snapshot = json.loads((demo / org / "snapshot.json").read_text())
    assert insights["as_of"] == snapshot["as_of"]
    cards = {c["id"]: c for c in insights["cards"]}
    assert set(cards) >= {"pace", "hygiene", "speed_to_lead", "client_health"}
    metrics = load().metrics
    for card in cards.values():
        assert card["next_step"] and card["headline"] and card["status"]
        assert card["metric"] is None or card["metric"] in metrics
    assert cards["pace"]["value"] == snapshot["metrics"]["pace"]
    assert cards["hygiene"]["value"] == snapshot["metrics"]["stale_deals"]
    assert cards["speed_to_lead"]["value"] == snapshot["metrics"]["waiting_leads"]
    assert cards["client_health"]["value"] == snapshot["metrics"]["clients_at_risk"]
    # the planted quiet client is the one the card says to call
    tables = truth[org]["tables"]
    quiet = next(c for c in tables["companies"] if c.id == truth[org]["planted"]["quiet_client"])
    assert cards["client_health"]["next_step"].startswith(f"Call {quiet.name}")
    assert cards["client_health"]["tone"] == "bad"


def test_weekly_card_repeats_the_reviews_top_change(demo):
    org = ORGS[0]
    review = json.loads((demo / org / "reviews.json").read_text())[0]
    card = next(
        c
        for c in json.loads((demo / org / "insights.json").read_text())["cards"]
        if c["id"] == "weekly_review"
    )
    assert review["top"][0]["headline"].startswith(card["headline"])
