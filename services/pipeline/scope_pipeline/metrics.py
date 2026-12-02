"""Load `data/metrics.yaml` and compute metrics over a company's marts (build plan 1.6).

The web app gets the same definitions as JSON with references already expanded
(`export_json`), so the browser runs exactly the SQL that the tests check here.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Literal

import duckdb
import yaml
from pydantic import BaseModel, ConfigDict, Field

METRICS_FILE = Path(__file__).resolve().parents[3] / "data" / "metrics.yaml"
REF = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")


class Metric(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str
    description: str
    unit: Literal["usd", "percent", "count", "minutes"]
    grain: str
    sql: str
    records: str | None = None


class MetricsFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1]
    metrics: list[Metric]


class Catalogue:
    def __init__(self, metrics: list[Metric]):
        self.metrics = {m.id: m for m in metrics}
        if len(self.metrics) != len(metrics):
            raise ValueError("metric ids must be unique")
        for m in metrics:
            for ref in REF.findall(m.sql):
                if ref not in self.metrics:
                    raise ValueError(f"{m.id} refers to unknown metric {ref}")
            if m.records and REF.search(m.records):
                raise ValueError(f"{m.id}: records SQL cannot refer to other metrics")
        for m in metrics:
            self.expanded(m.id)  # raises on a cycle

    def expanded(self, metric_id: str, _path: tuple[str, ...] = ()) -> str:
        if metric_id in _path:
            raise ValueError(f"metric cycle: {' -> '.join((*_path, metric_id))}")
        sql = self.metrics[metric_id].sql.strip()

        def sub(match: re.Match) -> str:
            inner = self.expanded(match.group(1), (*_path, metric_id))
            # metric SQL comes only from the reviewed metrics.yaml, never from user input
            return f"(SELECT value FROM ({inner}))"  # noqa: S608

        return REF.sub(sub, sql)

    def value(self, con: duckdb.DuckDBPyConnection, metric_id: str):
        rows = con.execute(self.expanded(metric_id)).fetchall()
        if len(rows) != 1:
            raise ValueError(f"{metric_id} returned {len(rows)} rows, expected 1")
        return rows[0][0]

    def records(self, con: duckdb.DuckDBPyConnection, metric_id: str) -> list[dict]:
        sql = self.metrics[metric_id].records
        if sql is None:
            raise ValueError(f"{metric_id} has no records query")
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]

    def export_json(self, path: Path) -> None:
        """The catalogue for the web app: one entry per metric, references expanded."""
        out = [
            {**m.model_dump(exclude={"sql"}), "sql": self.expanded(m.id)}
            for m in self.metrics.values()
        ]
        Path(path).write_text(json.dumps({"version": 1, "metrics": out}, indent=2) + "\n")


@cache
def load(path: Path = METRICS_FILE) -> Catalogue:
    data = MetricsFile.model_validate(yaml.safe_load(Path(path).read_text()))
    return Catalogue(data.metrics)


def marts_connection(marts_dir: Path) -> duckdb.DuckDBPyConnection:
    """A connection that sees only the marts, by their plain names, as the browser does."""
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    for path in sorted(Path(marts_dir).glob("*.parquet")):
        # names and paths are the build's own mart files
        view = f"CREATE VIEW {path.stem} AS SELECT * FROM read_parquet('{path.as_posix()}')"  # noqa: S608
        con.execute(view)
    return con
