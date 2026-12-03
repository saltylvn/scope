"""Org settings (tasks 4.1, 4.3): one validated shape for the API, the pipeline and the demo."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from scope_common.settings import LeadResponse, OrgSettings


def test_defaults_are_one_business_hour_weekdays_nine_to_five():
    s = OrgSettings()
    assert s.lead_response == LeadResponse(
        target_minutes=60, business_days=(1, 2, 3, 4, 5), day_start="09:00", day_end="17:00"
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"time_zone": "Mars/Olympus"},
        {"lead_response": {"day_start": "9am"}},
        {"lead_response": {"day_start": "17:00", "day_end": "09:00"}},
        {"lead_response": {"business_days": [0, 1]}},
        {"lead_response": {"business_days": []}},
        {"lead_response": {"target_minutes": 0}},
        {"unknown": True},
    ],
)
def test_bad_settings_are_rejected(bad):
    with pytest.raises(ValidationError):
        OrgSettings.model_validate(bad)


def test_from_store_reads_dynamodb_numbers_and_falls_back_to_defaults():
    stored = {
        "lead_response": {"target_minutes": Decimal(30), "business_days": [Decimal(6), Decimal(1)]},
        "goals_updated_by": "someone",
    }
    s = OrgSettings.from_store(stored, default_time_zone="America/Denver")
    assert s.time_zone == "America/Denver"
    assert s.lead_response.target_minutes == 30
    assert s.lead_response.business_days == (1, 6)
    assert OrgSettings.from_store({}).time_zone == "America/Los_Angeles"
