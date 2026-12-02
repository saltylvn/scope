"""Run the SQL transforms in order (build plan 1.5, design 6.2).

mapped rows (common model) ──curated/*.sql──▶ curated/<table>.parquet
                             ──marts/*.sql───▶ marts/<mart>.parquet

The same files run locally (this module), in Lambda (Phase 3), and the marts are what the
browser loads. Every transform is one SELECT; the runner does the writing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import pyarrow as pa

from scope_common.model import TABLES, Row, to_arrow

SQL_DIR = Path(__file__).resolve().parents[3] / "data" / "sql"
MART_LIMIT_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True)
class BuildInfo:
    org_id: str
    company_name: str
    source_system: str
    as_of: date


def ordered_sql(folder: Path) -> list[tuple[str, str]]:
    """(table name, SQL) for each file in name order; a leading `NN_` is dropped."""
    out = []
    for path in sorted(Path(folder).glob("*.sql")):
        name = re.sub(r"^\d+_", "", path.stem)
        out.append((name, path.read_text()))
    return out


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.execute("CREATE SCHEMA marts")
    con.execute("SET search_path = 'main,marts'")
    return con


def _write_parquet(con: duckdb.DuckDBPyConnection, qualified: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY {qualified} TO '{path.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")


def build(
    tables: dict[str, list[Row]],
    info: BuildInfo,
    out: Path,
    sql_dir: Path = SQL_DIR,
) -> duckdb.DuckDBPyConnection:
    """Build curated tables and marts from mapped rows. Writes Parquet under `out` and returns
    the open connection, so callers (tests, the metrics loader) can query the result."""
    out = Path(out)
    con = connect()
    for table in TABLES:
        arrow = to_arrow(table, tables.get(table, []))
        con.register(f"mapped_{table}", arrow)
    con.register(
        "build_info",
        pa.table(
            {
                "org_id": [info.org_id],
                "company_name": [info.company_name],
                "source_system": [info.source_system],
                "as_of": pa.array([info.as_of], pa.date32()),
            }
        ),
    )

    for name, sql in ordered_sql(sql_dir / "curated"):
        con.execute(f"CREATE TABLE main.{name} AS {sql}")
        _write_parquet(con, f"main.{name}", out / "curated" / f"{name}.parquet")

    for name, sql in ordered_sql(sql_dir / "marts"):
        con.execute(f"CREATE TABLE marts.{name} AS {sql}")
        path = out / "marts" / f"{name}.parquet"
        _write_parquet(con, f"marts.{name}", path)
        size = path.stat().st_size
        if size > MART_LIMIT_BYTES:
            raise ValueError(f"mart {name} is {size} bytes, over the 5 MB limit")
    return con
