"""Run the SQL transforms in order (build plan 1.5, design 6.2).

mapped rows (common model) ──curated/*.sql──▶ curated/<table>.parquet
                             ──marts/*.sql───▶ marts/<mart>.parquet  (the lake's copy)
                                              └▶ marts/<mart>.arrow    (what the browser loads)

The same files run locally (this module), in Lambda (Phase 3), and the marts are what the
browser loads. Every transform is one SELECT; the runner does the writing.

Why the browser gets Arrow IPC rather than Parquet: current DuckDB-Wasm builds do not include
the Parquet reader; they download it at run time from extensions.duckdb.org. Arrow IPC is read
by the core build, so the app needs nothing from a third-party host. CloudFront compresses the
files in transit.

Marts store timestamps as plain `TIMESTAMP` in UTC, not `TIMESTAMPTZ`: time-zone arithmetic
needs the ICU extension, which DuckDB-Wasm also downloads at run time. With plain UTC
timestamps the metric SQL runs unchanged in both places.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.ipc

from scope_common.model import TABLES, Row, to_arrow
from scope_common.settings import OrgSettings, minutes_of

from .paths import DATA_DIR

SQL_DIR = DATA_DIR / "sql"
MART_LIMIT_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True)
class BuildInfo:
    org_id: str
    company_name: str
    source_system: str
    as_of: date
    settings: OrgSettings = field(default_factory=OrgSettings)


def build_info_table(info: BuildInfo) -> pa.Table:
    """One row of build facts and the org settings that shape the marts (meta mart)."""
    lead = info.settings.lead_response
    return pa.table(
        {
            "org_id": [info.org_id],
            "company_name": [info.company_name],
            "source_system": [info.source_system],
            "as_of": pa.array([info.as_of], pa.date32()),
            "time_zone": [info.settings.time_zone],
            "lead_target_minutes": pa.array([lead.target_minutes], pa.int32()),
            "business_days": pa.array([list(lead.business_days)], pa.list_(pa.int32())),
            "day_start_minute": pa.array([minutes_of(lead.day_start)], pa.int32()),
            "day_end_minute": pa.array([minutes_of(lead.day_end)], pa.int32()),
        }
    )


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


def _drop_time_zones(con: duckdb.DuckDBPyConnection, qualified: str) -> None:
    """Rewrite TIMESTAMPTZ columns as UTC TIMESTAMP (the connection's time zone is UTC)."""
    zoned = [
        row[0]
        for row in con.execute(f"DESCRIBE {qualified}").fetchall()
        if row[1] == "TIMESTAMP WITH TIME ZONE"
    ]
    if zoned:
        casts = ", ".join(f'CAST("{c}" AS TIMESTAMP) AS "{c}"' for c in zoned)
        con.execute(
            f"CREATE OR REPLACE TABLE {qualified} AS SELECT * REPLACE ({casts}) FROM {qualified}"  # noqa: S608
        )


def _write_arrow(con: duckdb.DuckDBPyConnection, qualified: str, path: Path) -> None:
    """Uncompressed Arrow IPC stream: the browser's Arrow reader does not support IPC
    compression, and CloudFront compresses in transit anyway."""
    table = con.sql(f"SELECT * FROM {qualified}").to_arrow_table()  # noqa: S608
    with pa.OSFile(str(path), "wb") as sink, pa.ipc.new_stream(sink, table.schema) as writer:
        writer.write_table(table)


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
    con.register("build_info", build_info_table(info))

    for name, sql in ordered_sql(sql_dir / "curated"):
        con.execute(f"CREATE TABLE main.{name} AS {sql}")
        _write_parquet(con, f"main.{name}", out / "curated" / f"{name}.parquet")

    for name, sql in ordered_sql(sql_dir / "marts"):
        con.execute(f"CREATE TABLE marts.{name} AS {sql}")
        _drop_time_zones(con, f"marts.{name}")
        path = out / "marts" / f"{name}.parquet"
        _write_parquet(con, f"marts.{name}", path)
        arrow_path = path.with_suffix(".arrow")
        _write_arrow(con, f"marts.{name}", arrow_path)
        for written in (path, arrow_path):
            size = written.stat().st_size
            if size > MART_LIMIT_BYTES:
                raise ValueError(f"mart {written.name} is {size} bytes, over the 5 MB limit")
    return con
