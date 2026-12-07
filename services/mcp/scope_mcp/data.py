"""Where the MCP server reads from: a demo build folder (`make demo-data` writes `dist/demo/`).

    <root>/companies.json            the seeded companies (the only company ids the server accepts)
    <root>/<company_id>/marts/*.parquet

Every value comes from the reviewed metric catalogue and the app's own modules (AGENTS.md rule 3);
this module only opens the marts and turns DuckDB values into JSON. It never writes: each call
opens an in-memory DuckDB with read-only views over the mart files, and closes it.

This is the seam for later phases: a client deployment reads the same marts from its data
bucket (8.2), and the public endpoint reads this demo build (8.3).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
from pydantic import BaseModel, ConfigDict, Field

from scope_pipeline.insights import build_insights
from scope_pipeline.metrics import Catalogue, marts_connection
from scope_pipeline.metrics import load as load_metrics
from scope_pipeline.review import weekly_reviews


class Company(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    org_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")
    company_name: str


def plain(value: Any) -> Any:
    """DuckDB values as JSON values: Decimal to float, dates to ISO strings."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    return value


class DemoData:
    def __init__(self, root: Path, catalogue: Catalogue | None = None):
        self.root = Path(root)
        self.catalogue = catalogue or load_metrics()
        listing = json.loads((self.root / "companies.json").read_text())
        self.companies = {c.org_id: c for c in (Company.model_validate(e) for e in listing)}
        if not self.companies:
            raise ValueError(f"no companies in {self.root / 'companies.json'}")
        for org_id in self.companies:
            if not (self.root / org_id / "marts").is_dir():
                raise ValueError(f"{org_id} has no marts under {self.root}")

    @contextmanager
    def connect(self, org_id: str) -> Iterator[duckdb.DuckDBPyConnection]:
        if org_id not in self.companies:  # the tools' schemas already refuse it; belt and braces
            raise ValueError(f"unknown company {org_id!r}")
        con = marts_connection(self.root / org_id / "marts")
        try:
            yield con
        finally:
            con.close()

    def _values(self, con: duckdb.DuckDBPyConnection) -> dict[str, float | None]:
        """Every metric's value, exactly as `scope_pipeline.demo.write_snapshot` computes them."""
        out: dict[str, float | None] = {}
        for metric_id in self.catalogue.metrics:
            value = self.catalogue.value(con, metric_id)
            out[metric_id] = None if value is None else float(value)
        return out

    @staticmethod
    def _meta(con: duckdb.DuckDBPyConnection) -> tuple[str, str]:
        row = con.execute("SELECT as_of, quarter_label FROM meta").fetchone()
        if row is None:
            raise ValueError("the meta mart is empty")
        return row[0].isoformat(), row[1]

    def snapshot(self, org_id: str) -> dict[str, Any]:
        with self.connect(org_id) as con:
            values = self._values(con)
            as_of, quarter = self._meta(con)
        return {
            "company_id": org_id,
            "company_name": self.companies[org_id].company_name,
            "as_of": as_of,
            "quarter": quarter,
            "metrics": [
                {
                    "id": m.id,
                    "label": m.label,
                    "value": values[m.id],
                    "unit": m.unit,
                    "period": m.grain,
                }
                for m in self.catalogue.metrics.values()
            ],
        }

    def metric(self, org_id: str, metric_id: str, breakdown: bool, limit: int) -> dict[str, Any]:
        m = self.catalogue.metrics[metric_id]
        with self.connect(org_id) as con:
            value = self.catalogue.value(con, metric_id)
            as_of, _ = self._meta(con)
            rows = self.catalogue.records(con, metric_id) if breakdown else None
        out: dict[str, Any] = {
            "company_id": org_id,
            "as_of": as_of,
            "metric": m.id,
            "label": m.label,
            "value": None if value is None else float(value),
            "unit": m.unit,
            "period": m.grain,
            "definition": m.description,
        }
        if rows is not None:
            out["total_records"] = len(rows)
            out["records"] = plain(rows[:limit])
        return out

    def insights(self, org_id: str) -> dict[str, Any]:
        """The insight cards, built by `scope_pipeline.insights` as the demo build does."""
        with self.connect(org_id) as con:
            values = self._values(con)
            as_of, _ = self._meta(con)
            reviews = weekly_reviews(con)
            cards = build_insights(con, self.catalogue, values, reviews[0] if reviews else None)
        # the same JSON the demo build writes to insights.json
        return {
            "company_id": org_id,
            "as_of": as_of,
            "cards": json.loads(json.dumps(cards, default=str)),
        }

    def client_health(self, org_id: str) -> dict[str, Any]:
        """Clients by risk with reasons: the `clients_at_risk` and `clients_to_watch` metrics and
        the rows behind them."""
        with self.connect(org_id) as con:
            as_of, _ = self._meta(con)
            groups = {
                key: (self.catalogue.value(con, mid), self.catalogue.records(con, mid))
                for key, mid in (("at_risk", "clients_at_risk"), ("to_watch", "clients_to_watch"))
            }
        return {
            "company_id": org_id,
            "as_of": as_of,
            **{
                key: {"count": int(count), "clients": plain(rows)}
                for key, (count, rows) in groups.items()
            },
        }
