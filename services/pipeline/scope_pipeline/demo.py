"""Build the public demo's data: seed → map → curated → marts, for every demo company.

    python -m scope_pipeline.demo --seed 42 --out dist/demo

Writes `dist/demo/<org>/curated/*.parquet`, `dist/demo/<org>/marts/*.{parquet,arrow}`,
`dist/demo/<org>/snapshot.json` (every metric's value and the list of marts),
`dist/demo/<org>/health.json` (the build's step times, for Settings), and
`dist/demo/companies.json` (the company switcher's list), and `dist/demo/metrics.json` (the
metric catalogue with references expanded).
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from datetime import UTC, date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from time import monotonic

from scope_common.model import Deal, Goal, Row
from scope_common.settings import OrgSettings
from scope_connectors.mapping import map_company
from scope_seed import generate

from .ask import AskDatabase
from .ask_rules import benchmark_answers
from .insights import build_insights
from .metrics import load as load_metrics
from .metrics import marts_connection
from .readiness import build_readiness
from .review import weekly_reviews
from .transform import BuildInfo, build


def _quarter(d: date) -> tuple[int, int]:
    return d.year, (d.month - 1) // 3 + 1


def demo_goals(tables: dict[str, list[Row]], org_id: str, as_of: date) -> list[Goal]:
    """A revenue goal for the current quarter that makes the pace gauge worth reading: about
    15% above where the quarter is heading (won so far, plus open deals due this quarter at a
    flat 45% chance), rounded to the nearest thousand. In a real deployment the owner enters
    goals in Settings (task 4.1)."""
    year, q = _quarter(as_of)
    won = Decimal(0)
    due = Decimal(0)
    next_quarter = date(year + (q == 4), 1 if q == 4 else q * 3 + 1, 1)
    for d in tables["deals"]:
        if not isinstance(d, Deal):
            raise TypeError("deals table holds a non-Deal row")
        amount = d.amount or Decimal(0)
        if d.is_won and d.closed_at and _quarter(d.closed_at.date()) == (year, q):
            won += amount
        elif d.is_won is None and d.close_date and d.close_date < next_quarter:
            due += amount
    heading = won + due * Decimal("0.45")
    target = (heading * Decimal("1.15") / 1000).quantize(Decimal(1), ROUND_HALF_UP) * 1000
    return [
        Goal(
            org_id=org_id,
            source_system="scope",
            source_id=f"demo-goal-{year}-Q{q}",
            synced_at=datetime.combine(as_of, time(), tzinfo=UTC),
            period=f"{year}-Q{q}",
            metric="won_revenue",
            target=max(target, Decimal(1000)),
            owner_id=None,
        )
    ]


def write_snapshot(company_out: Path, as_of: date) -> dict:
    """Every metric's value for one company, so the app can paint headline numbers before the
    in-browser database has loaded. Computed from the same catalogue the browser uses.

    Also records the goals and settings the marts were built with (4.1, 4.3): when someone
    saves a different goal, the browser knows to recompute the metrics that read it."""
    catalogue = load_metrics()
    con = marts_connection(company_out / "marts")
    values = {}
    for metric_id in catalogue.metrics:
        value = catalogue.value(con, metric_id)
        values[metric_id] = None if value is None else float(value)
    goals = [
        {"period": p, "metric": m, "target": float(t), "owner_id": o}
        for p, m, t, o in con.execute(
            "SELECT period, metric, target, owner_id FROM goals ORDER BY period, metric"
        ).fetchall()
    ]
    meta = con.execute(
        "SELECT quarter_label, time_zone, lead_target_minutes, business_days, day_start_minute,"
        " day_end_minute FROM meta"
    ).fetchone()
    con.close()
    quarter, time_zone, target, days, start, end = meta
    marts = sorted(p.stem for p in (company_out / "marts").glob("*.arrow"))
    snapshot = {
        "as_of": as_of.isoformat(),
        "quarter": quarter,
        "marts": marts,
        "metrics": values,
        "goals": goals,
        "settings": {
            "time_zone": time_zone,
            "lead_response": {
                "target_minutes": target,
                "business_days": list(days),
                "day_start": f"{start // 60:02d}:{start % 60:02d}",
                "day_end": f"{end // 60:02d}:{end % 60:02d}",
            },
        },
    }
    (company_out / "snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    return snapshot


def write_reviews(company_out: Path) -> list[dict]:
    """The latest weekly reviews (task 4.7), newest first, for the Weekly review screen."""
    con = marts_connection(company_out / "marts")
    reviews = weekly_reviews(con)
    con.close()
    (company_out / "reviews.json").write_text(json.dumps(reviews, indent=2) + "\n")
    return reviews


def write_readiness(company_out: Path, as_of: str) -> dict:
    """The AI readiness report (task 4.6) from the readiness mart."""
    con = marts_connection(company_out / "marts")
    report = build_readiness(con, as_of)
    con.close()
    (company_out / "readiness.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def write_ask_answers(company_out: Path) -> None:
    """The 20 benchmark questions answered by the rules (6.3); the browser's answers must match."""
    db = AskDatabase(company_out / "marts")
    try:
        answers = benchmark_answers(db)
    finally:
        db.close()
    (company_out / "ask-answers.json").write_text(json.dumps(answers, indent=2) + "\n")


def write_insights(company_out: Path, snapshot: dict, reviews: list[dict]) -> dict:
    """The insight cards (task 4.5) from the metric values and the latest weekly review."""
    con = marts_connection(company_out / "marts")
    cards = build_insights(
        con, load_metrics(), snapshot["metrics"], reviews[0] if reviews else None
    )
    con.close()
    insights = {"as_of": snapshot["as_of"], "cards": cards}
    (company_out / "insights.json").write_text(json.dumps(insights, indent=2, default=str) + "\n")
    return insights


def write_health(company_out: Path, ran_at: datetime, timings: dict[str, float]) -> dict:
    """What Settings shows as system health (3.8). In the demo the pipeline runs when the site
    is built, so these are that build's real step times; a deployment reads its own runs."""
    at = ran_at.isoformat().replace("+00:00", "Z")
    latest = [
        {
            "component": component,
            "status": "succeeded",
            "started_at": at,
            "finished_at": at,
            "detail": {"seconds": round(seconds, 2)},
        }
        for component, seconds in timings.items()
    ]
    health = {
        "latest": latest,
        "runs": latest,
        "note": "In the demo, the pipeline runs on seeded data each time the site is built.",
    }
    (company_out / "health.json").write_text(json.dumps(health, indent=2) + "\n")
    return health


def build_demo(seed: int, today: date, out: Path) -> list[dict]:
    out = Path(out)
    synced = datetime.combine(today, time(6), tzinfo=UTC)
    with tempfile.TemporaryDirectory() as tmp:
        manifest = generate(seed=seed, today=today, out=Path(tmp))
        for entry in manifest:
            org = entry["org_id"]
            timings = {}
            t0 = monotonic()
            tables = map_company(Path(tmp) / org, synced)
            tables["goals"] = demo_goals(tables, org, today)
            timings["sync"] = monotonic() - t0
            target = out / org
            if target.exists():
                shutil.rmtree(target)
            t0 = monotonic()
            con = build(
                tables,
                BuildInfo(
                    org,
                    entry["company_name"],
                    entry["source_system"],
                    today,
                    OrgSettings(time_zone=entry["time_zone"]),
                ),
                target,
            )
            con.close()
            timings["transform"] = monotonic() - t0
            t0 = monotonic()
            snapshot = write_snapshot(target, today)
            reviews = write_reviews(target)
            write_insights(target, snapshot, reviews)
            write_readiness(target, snapshot["as_of"])
            write_ask_answers(target)
            timings["metrics"] = monotonic() - t0
            write_health(target, synced, timings)
    load_metrics().export_json(out / "metrics.json")
    (out / "companies.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--today", type=date.fromisoformat, default=datetime.now(UTC).date())
    parser.add_argument("--out", type=Path, default=Path("dist/demo"))
    args = parser.parse_args()
    for entry in build_demo(args.seed, args.today, args.out):
        print(f"built {entry['org_id']} ({entry['source_system']})")


if __name__ == "__main__":
    main()
