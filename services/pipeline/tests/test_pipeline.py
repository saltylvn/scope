"""Tasks 1.5 and 1.6: the SQL transforms and the metric catalogue.

Every metric is checked against a value calculated by hand, in plain Python, from the mapped
common-model rows, never from the SQL being tested.
"""

from __future__ import annotations

import json
import statistics
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from scope_pipeline.demo import build_demo
from scope_pipeline.metrics import Catalogue, Metric, load, marts_connection
from scope_pipeline.transform import MART_LIMIT_BYTES

TODAY = date(2026, 12, 2)
NOW = datetime.combine(TODAY + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
Q_START = datetime(2026, 10, 1, tzinfo=UTC)
Q_END = date(2026, 12, 31)
ORGS = ("lumen-lark-creative", "ridgeline-managed-it", "cedar-pine-home")
TIME_ZONES = {
    "lumen-lark-creative": "America/Los_Angeles",
    "ridgeline-managed-it": "America/Denver",
    "cedar-pine-home": "America/Chicago",
}


def business_minutes(start: datetime, end: datetime, tz: str) -> float:
    """Minutes between two instants that fall Monday to Friday, 9:00 to 17:00 local time (the
    default settings), walked one local day at a time."""
    zone = ZoneInfo(tz)
    a = start.astimezone(zone).replace(tzinfo=None)
    b = end.astimezone(zone).replace(tzinfo=None)
    total = 0.0
    day = datetime(a.year, a.month, a.day)
    while day <= b:
        if day.isoweekday() <= 5:
            lo = max(a, day + timedelta(hours=9))
            hi = min(b, day + timedelta(hours=17))
            total += max(0.0, (hi - lo).total_seconds() / 60)
        day += timedelta(days=1)
    return total


@pytest.fixture(scope="module")
def demo(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("demo")
    started = time.monotonic()
    build_demo(seed=42, today=TODAY, out=out)
    elapsed = time.monotonic() - started
    assert elapsed < 30, f"demo build took {elapsed:.1f}s"
    return out


@pytest.fixture(scope="module")
def truth(tmp_path_factory):
    """Ground truth and mapped rows, rebuilt independently of the transforms."""
    from scope_connectors.mapping import map_company
    from scope_seed import generate

    out = tmp_path_factory.mktemp("seed")
    generate(seed=42, today=TODAY, out=out)
    synced = datetime.combine(TODAY, datetime.min.time(), tzinfo=UTC) + timedelta(hours=6)
    return {
        org: {
            "tables": map_company(out / org, synced),
            "planted": json.loads((out / org / "truth.json").read_text())["planted"],
        }
        for org in ORGS
    }


def con_for(demo, org):
    return marts_connection(demo / org / "marts")


# ------------------------------------------------------------------ transforms (1.5)


def test_every_mart_is_under_5_mb(demo):
    marts = list(demo.glob("*/marts/*.parquet"))
    assert len(marts) >= 3 * 10
    assert all(p.stat().st_size < MART_LIMIT_BYTES for p in marts)


def test_browser_marts_are_arrow_with_plain_utc_timestamps(demo):
    """DuckDB-Wasm reads Arrow IPC without extensions, and has no ICU for time-zone arithmetic."""
    import pyarrow as pa

    for org in ORGS:
        marts = demo / org / "marts"
        snapshot = json.loads((demo / org / "snapshot.json").read_text())
        assert snapshot["marts"] == sorted(p.stem for p in marts.glob("*.parquet"))
        for name in snapshot["marts"]:
            with pa.ipc.open_stream(marts / f"{name}.arrow") as reader:
                schema = reader.schema
            for field in schema:
                if pa.types.is_timestamp(field.type):
                    assert field.type.tz is None, f"{org}/{name}.{field.name} has a time zone"


def test_curated_tables_cover_the_common_model(demo):
    for org in ORGS:
        names = {p.stem for p in (demo / org / "curated").glob("*.parquet")}
        assert names == {
            "companies",
            "contacts",
            "deals",
            "deal_stage_history",
            "activities",
            "owners",
            "goals",
        }


def test_demo_lists_companies_and_metrics(demo):
    companies = json.loads((demo / "companies.json").read_text())
    assert [c["org_id"] for c in companies] == list(ORGS)
    metrics = json.loads((demo / "metrics.json").read_text())
    assert all("{{" not in m["sql"] for m in metrics["metrics"])


@pytest.mark.parametrize("org", ORGS)
def test_marts_flag_the_planted_problems(demo, truth, org):
    con = con_for(demo, org)
    planted = truth[org]["planted"]

    def ids(sql):
        return {r[0] for r in con.execute(sql).fetchall()}

    assert ids("SELECT id FROM deals WHERE is_stale") == set(planted["stale_deals"])
    assert ids("SELECT id FROM deals WHERE is_past_due") == set(planted["past_due_deals"])
    # leads from the 21 days before NOW, the window the seed tests use
    recent = "SELECT id FROM leads WHERE created_at >= TIMESTAMPTZ '2026-11-12 00:00:00+00' AND "
    assert ids(recent + "status = 'waiting'") == set(planted["waiting_leads"])
    assert ids(recent + "status = 'slow'") == set(planted["slow_leads"])
    assert ids("SELECT id FROM clients WHERE health = 'red'") == {planted["quiet_client"]}
    assert ids("SELECT id FROM clients WHERE health = 'yellow'") == set(planted["drifting_clients"])
    reasons = con.execute(
        "SELECT reasons FROM clients WHERE id = ?", [planted["quiet_client"]]
    ).fetchone()[0]
    assert any(r.startswith("No reply or meeting in") for r in reasons)
    assert "We kept reaching out with no reply" in reasons
    assert any(r.startswith("Renewal closes in") for r in reasons)


@pytest.mark.parametrize("org", ORGS)
def test_stage_win_rates_are_ordered_and_bounded(demo, org):
    rows = (
        con_for(demo, org)
        .execute("SELECT stage_order, win_rate, closed_deals, won_deals FROM stage_win_rates")
        .fetchall()
    )
    assert [r[0] for r in rows] == list(range(1, len(rows) + 1))
    for _, rate, closed, won in rows:
        assert 0 <= won <= closed
        assert rate == pytest.approx(won / closed if closed else 0, abs=1e-4)


# --------------------------------------------------------------------- metrics (1.6)


def hand(tables, tz):
    """The metrics, computed directly from common-model rows."""
    deals = tables["deals"]
    won_q = sum((d.amount for d in deals if d.is_won and d.closed_at >= Q_START), Decimal(0))
    open_pipeline = sum((d.amount for d in deals if d.is_won is None), Decimal(0))
    closed_365 = [d for d in deals if d.is_won is not None and d.closed_at >= NOW - timedelta(365)]
    win_rate = sum(d.is_won for d in closed_365) / len(closed_365)

    history: dict[str, set[str]] = {}
    for h in tables["deal_stage_history"]:
        history.setdefault(h.deal_id, set()).add(h.stage)
    rate = {}
    for stage in {d.stage for d in deals if d.is_won is None}:
        reached = [d for d in closed_365 if stage in history[d.id]]
        rate[stage] = round(sum(d.is_won for d in reached) / len(reached), 4) if reached else 0
    due = [d for d in deals if d.is_won is None and d.close_date <= Q_END]
    forecast = sum((d.amount * Decimal(str(rate[d.stage])) for d in due), Decimal(0))
    upside = sum((d.amount * (1 - Decimal(str(rate[d.stage]))) for d in due), Decimal(0))

    first_out: dict[str, datetime] = {}
    for a in tables["activities"]:
        if a.direction == "outbound" and a.contact_id:
            first_out[a.contact_id] = min(first_out.get(a.contact_id, a.occurred_at), a.occurred_at)
    recent = [c for c in tables["contacts"] if c.created_at >= NOW - timedelta(30)]
    business = {
        c.id: business_minutes(c.created_at, first_out[c.id], tz)
        for c in recent
        if c.id in first_out
    }
    minutes = [int(m) for m in business.values()]
    in_target = sum(1 for m in business.values() if m <= 60)
    goal = tables["goals"][0].target
    return {
        "won_revenue_qtd": won_q,
        "open_pipeline": open_pipeline,
        "win_rate": round(win_rate, 4),
        "weighted_forecast": forecast,
        "forecast_upside": upside,
        "revenue_goal": goal,
        "pace": round((won_q + forecast) / goal, 4),
        "goal_gap": max(goal - won_q - forecast, Decimal(0)),
        "median_response_minutes": statistics.median(minutes),
        "leads_in_target": round(in_target / len(recent), 4),
        "waiting_leads": sum(1 for c in recent if c.id not in first_out),
    }


@pytest.mark.parametrize("org", ORGS)
def test_metrics_match_hand_calculation(demo, truth, org):
    from scope_pipeline.demo import demo_goals

    tables = dict(truth[org]["tables"])
    tables["goals"] = demo_goals(tables, org, TODAY)
    expected = hand(tables, TIME_ZONES[org])
    con = con_for(demo, org)
    catalogue = load()
    for metric_id, want in expected.items():
        got = catalogue.value(con, metric_id)
        assert float(got) == pytest.approx(float(want), abs=0.02), metric_id


@pytest.mark.parametrize("org", ORGS)
def test_counted_metrics_match_planted_problems(demo, truth, org):
    con = con_for(demo, org)
    catalogue = load()
    planted = truth[org]["planted"]
    assert catalogue.value(con, "stale_deals") == len(planted["stale_deals"])
    assert catalogue.value(con, "past_due_deals") == len(planted["past_due_deals"])
    assert catalogue.value(con, "clients_at_risk") == 1
    assert catalogue.value(con, "clients_to_watch") == len(planted["drifting_clients"])
    assert {r["id"] for r in catalogue.records(con, "stale_deals")} == set(planted["stale_deals"])


def test_every_metric_returns_one_row_and_every_records_query_runs(demo):
    catalogue = load()
    con = con_for(demo, ORGS[0])
    for m in catalogue.metrics.values():
        catalogue.value(con, m.id)
        if m.records:
            catalogue.records(con, m.id)


def metric(id_, sql, **kw):
    return Metric(id=id_, label=id_, description=id_, unit="count", grain="snapshot", sql=sql, **kw)


def test_catalogue_rejects_unknown_references_and_cycles():
    with pytest.raises(ValueError, match="unknown metric"):
        Catalogue([metric("a", "SELECT {{ b }} AS value")])
    with pytest.raises(ValueError, match="cycle"):
        Catalogue([metric("a", "SELECT {{ b }} AS value"), metric("b", "SELECT {{ a }} AS value")])
    with pytest.raises(ValueError, match="unique"):
        Catalogue([metric("a", "SELECT 1 AS value"), metric("a", "SELECT 2 AS value")])


def test_references_expand_to_subqueries():
    c = Catalogue([metric("a", "SELECT 2 AS value"), metric("b", "SELECT {{ a }} * 3 AS value")])
    assert c.expanded("b") == "SELECT (SELECT value FROM (SELECT 2 AS value)) * 3 AS value"


@pytest.mark.parametrize("org", ORGS)
def test_planted_slow_leads_stay_slow_in_business_hours(demo, truth, org):
    """Task 4.3: business hours shorten response times but never hide a planted slow lead, and
    every planted waiting lead is past the target and listed as waiting."""
    con = con_for(demo, org)
    planted = truth[org]["planted"]
    slow = con.execute(
        "SELECT id, business_response_minutes, response_minutes FROM leads WHERE status = 'slow'"
    ).fetchall()
    assert set(planted["slow_leads"]) <= {r[0] for r in slow}
    assert all(r[1] <= r[2] for r in slow)
    waiting = {
        r[0]: r[1]
        for r in con.execute("SELECT id, is_overdue FROM leads WHERE status = 'waiting'").fetchall()
    }
    assert set(planted["waiting_leads"]) <= set(waiting)
    assert all(waiting[i] for i in planted["waiting_leads"])
    meta = con.execute("SELECT time_zone, lead_target_minutes FROM meta").fetchone()
    assert meta == (TIME_ZONES[org], 60)


def test_business_minutes_skip_nights_and_weekends():
    friday_5pm = datetime(2026, 11, 27, 17, 0, tzinfo=ZoneInfo("America/Chicago"))
    monday_910 = datetime(2026, 11, 30, 9, 10, tzinfo=ZoneInfo("America/Chicago"))
    assert business_minutes(friday_5pm, monday_910, "America/Chicago") == 10


@pytest.mark.parametrize("org", ORGS)
def test_gap_view_lists_deals_until_the_gap_is_covered(demo, org):
    """Task 4.2: the upside list is ordered biggest first, its running total ends at the
    metric, and forecast + upside equals every deal due this quarter at full amount."""
    con = con_for(demo, org)
    catalogue = load()
    rows = catalogue.records(con, "forecast_upside")
    assert [r["upside_amount"] for r in rows] == sorted(
        (r["upside_amount"] for r in rows), reverse=True
    )
    total = float(catalogue.value(con, "forecast_upside"))
    assert float(rows[-1]["cumulative_upside"]) == pytest.approx(total, abs=0.05)
    due = con.execute(
        "SELECT sum(amount) FROM deals, meta WHERE status = 'open' AND close_date <= quarter_end"
    ).fetchone()[0]
    forecast = float(catalogue.value(con, "weighted_forecast"))
    assert forecast + total == pytest.approx(float(due), abs=0.05)


@pytest.mark.parametrize("org", ORGS)
def test_client_health_explains_every_flag(demo, truth, org):
    """Task 4.4: the planted quiet client is red for the right reasons, the drifting clients are
    yellow, and no client is flagged without at least one stated reason."""
    con = con_for(demo, org)
    planted = truth[org]["planted"]
    rows = {
        r[0]: (r[1], list(r[2]), r[3])
        for r in con.execute("SELECT id, health, reasons, days_to_renewal FROM clients").fetchall()
    }
    health, reasons, days_to_renewal = rows[planted["quiet_client"]]
    assert health == "red"
    assert reasons[0].startswith("No reply or meeting in ")
    assert int(reasons[0].split()[5]) > 45
    assert "We kept reaching out with no reply" in reasons
    assert f"Renewal closes in {days_to_renewal} days" in reasons
    for client in planted["drifting_clients"]:
        assert rows[client][0] == "yellow"
    assert all(r for h, r, _ in rows.values() if h != "green")
