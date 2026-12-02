"""Build the public demo's data: seed → map → curated → marts, for every demo company.

    python -m scope_pipeline.demo --seed 42 --out dist/demo

Writes `dist/demo/<org>/curated/*.parquet`, `dist/demo/<org>/marts/*.{parquet,arrow}`,
`dist/demo/<org>/snapshot.json` (every metric's value and the list of marts), and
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

from scope_common.model import Deal, Goal, Row
from scope_connectors.mapping import map_company
from scope_seed import generate

from .metrics import load as load_metrics
from .metrics import marts_connection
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
    in-browser database has loaded. Computed from the same catalogue the browser uses."""
    catalogue = load_metrics()
    con = marts_connection(company_out / "marts")
    values = {}
    for metric_id in catalogue.metrics:
        value = catalogue.value(con, metric_id)
        values[metric_id] = None if value is None else float(value)
    con.close()
    marts = sorted(p.stem for p in (company_out / "marts").glob("*.arrow"))
    snapshot = {"as_of": as_of.isoformat(), "marts": marts, "metrics": values}
    (company_out / "snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    return snapshot


def build_demo(seed: int, today: date, out: Path) -> list[dict]:
    out = Path(out)
    synced = datetime.combine(today, time(6), tzinfo=UTC)
    with tempfile.TemporaryDirectory() as tmp:
        manifest = generate(seed=seed, today=today, out=Path(tmp))
        for entry in manifest:
            org = entry["org_id"]
            tables = map_company(Path(tmp) / org, synced)
            tables["goals"] = demo_goals(tables, org, today)
            target = out / org
            if target.exists():
                shutil.rmtree(target)
            con = build(
                tables,
                BuildInfo(org, entry["company_name"], entry["source_system"], today),
                target,
            )
            con.close()
            write_snapshot(target, today)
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
