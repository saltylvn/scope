"""Schema tests for the common model (design 6.1, build plan 1.1)."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from pydantic import ValidationError

from scope_common import model as m

LINEAGE = {"org_id", "source_system", "source_id", "synced_at"}
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def lineage(**kw):
    return {"org_id": "acme", "source_system": "hubspot", "source_id": "1", "synced_at": NOW} | kw


def test_all_seven_tables_exist():
    assert set(m.TABLES) == {
        "companies",
        "contacts",
        "deals",
        "deal_stage_history",
        "activities",
        "owners",
        "goals",
    }


@pytest.mark.parametrize("name", list(m.TABLES))
def test_every_table_carries_lineage_columns(name):
    assert set(m.TABLES[name].model_fields) >= LINEAGE


@pytest.mark.parametrize("name", list(m.TABLES))
def test_arrow_schema_matches_model_fields(name):
    schema = m.arrow_schema(name)
    assert schema.names == list(m.TABLES[name].model_fields)


@pytest.mark.parametrize(
    ("name", "required"),
    [
        ("companies", {"id", "name", "owner_id", "lifecycle", "created_at"}),
        ("contacts", {"id", "company_id", "email_hash", "created_at", "source"}),
        (
            "deals",
            {
                "id",
                "company_id",
                "owner_id",
                "pipeline",
                "stage",
                "amount",
                "close_date",
                "created_at",
                "closed_at",
                "is_won",
                "deal_type",
            },
        ),
        ("deal_stage_history", {"deal_id", "stage", "entered_at", "exited_at"}),
        (
            "activities",
            {
                "id",
                "type",
                "direction",
                "owner_id",
                "contact_id",
                "company_id",
                "deal_id",
                "occurred_at",
            },
        ),
        ("owners", {"id", "name", "email", "team"}),
        ("goals", {"period", "metric", "target", "owner_id"}),
    ],
)
def test_key_fields_from_design(name, required):
    assert required <= set(m.TABLES[name].model_fields)


def test_deal_round_trips_through_parquet(tmp_path):
    deal = m.Deal(
        **lineage(),
        id="d1",
        company_id="c1",
        owner_id="o1",
        pipeline="sales",
        stage="proposal",
        amount=Decimal("12500.00"),
        close_date=date(2026, 12, 31),
        created_at=NOW,
        closed_at=None,
        is_won=None,
        deal_type="new",
    )
    path = tmp_path / "deals.parquet"
    pq.write_table(m.to_arrow("deals", [deal]), path)
    back = pq.read_table(path)
    assert back.schema.equals(m.arrow_schema("deals"))
    assert m.Deal(**back.to_pylist()[0]) == deal


def test_timestamps_are_utc():
    assert m.arrow_schema("deals").field("created_at").type == pa.timestamp("us", tz="UTC")


def test_naive_timestamp_rejected():
    with pytest.raises(ValidationError):
        m.Owner(**lineage(synced_at=datetime(2026, 1, 1)), id="o", name="A", email=None, team=None)


def test_contact_email_must_be_a_hash_not_an_address():
    ok = "a" * 64
    m.Contact(**lineage(), id="p", company_id=None, email_hash=ok, created_at=NOW, source="web")
    with pytest.raises(ValidationError):
        m.Contact(
            **lineage(), id="p", company_id=None, email_hash="x@y.com", created_at=NOW, source="web"
        )


def test_hash_email_is_stable_and_case_insensitive():
    assert m.hash_email(" A@B.com ") == m.hash_email("a@b.com")
    assert len(m.hash_email("a@b.com")) == 64


VALID = {
    "Company": dict(id="c", name="Acme", owner_id=None, lifecycle="customer", created_at=NOW),
    "Activity": dict(
        id="a",
        type="call",
        direction="outbound",
        owner_id=None,
        contact_id=None,
        company_id=None,
        deal_id=None,
        occurred_at=NOW,
    ),
    "Deal": dict(
        id="d",
        company_id=None,
        owner_id=None,
        pipeline="p",
        stage="s",
        amount=None,
        close_date=None,
        created_at=NOW,
        closed_at=None,
        is_won=None,
        deal_type="new",
    ),
}


@pytest.mark.parametrize(
    ("cls", "field", "bad"),
    [
        ("Company", "lifecycle", "alien"),
        ("Activity", "type", "fax"),
        ("Activity", "direction", "sideways"),
        ("Deal", "deal_type", "mystery"),
    ],
)
def test_enums_reject_unknown_values(cls, field, bad):
    model = getattr(m, cls)
    model(**lineage(), **VALID[cls])  # the valid row is accepted
    with pytest.raises(ValidationError):
        model(**lineage(), **(VALID[cls] | {field: bad}))


def test_negative_deal_amount_rejected():
    with pytest.raises(ValidationError):
        m.Deal(
            **lineage(),
            id="d",
            company_id=None,
            owner_id=None,
            pipeline="p",
            stage="s",
            amount=Decimal("-1"),
            close_date=None,
            created_at=NOW,
            closed_at=None,
            is_won=None,
            deal_type="new",
        )


def test_unknown_columns_rejected():
    with pytest.raises(ValidationError):
        m.Owner(**lineage(), id="o", name="A", email=None, team=None, surprise=1)
