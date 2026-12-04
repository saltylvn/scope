"""Ask-your-data: approved views and the SQL guard (build plan 6.1, 6.2; design 9.4).

A question is answered by SQL that someone else wrote: the Analyst model, or a rule. Either way
the SQL is untrusted until this module says otherwise. Four layers, each enough on its own for
the common attacks, so one mistake is not a breach:

1. **Parse, do not pattern-match.** DuckDB parses the text (`json_serialize_sql`, which only
   accepts SELECT statements). It must be exactly one statement.
2. **Walk the tree with allowlists.** Every table is an approved `ask_*` view or a CTE defined in
   the same query; no schema or catalogue prefix; no table functions (`read_csv`, `glob`, ...);
   every function is on a short list; every expression and query node is a known kind.
3. **Run in a box.** A fresh in-memory database that holds only the marts and the views, with
   external access off and the configuration locked, so even an approved function cannot reach
   a file or the network.
4. **Limit what comes back.** The query is wrapped in `SELECT * FROM (...) LIMIT n`, and a timer
   interrupts it after a few seconds.

The guard runs on the server only. DuckDB-Wasm does not include the JSON extension that
parses SQL, and the browser never downloads extensions (design 23), so the browser runs no SQL a
person or a model wrote: only the reviewed rule SQL bundled with the app, which CI runs through
this guard (`test_every_rule_passes_the_guard`).
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from .metrics import Catalogue
from .metrics import load as load_catalogue
from .paths import DATA_DIR

MAX_SQL_CHARS = 2000
ROW_LIMIT = 200
TIMEOUT_SECONDS = 5.0
HOSTILE_FILE = DATA_DIR / "ask" / "hostile.json"

# Scalar, aggregate and window functions a question may need. Anything else is refused, which
# keeps out file and network readers, settings, the clock and DuckDB's system functions.
ALLOWED_FUNCTIONS = frozenset(
    {
        # arithmetic and text operators as DuckDB names them
        "+", "-", "*", "/", "%", "//", "||", "~~", "!~~", "~~*", "!~~*",
        # aggregates
        "count", "count_star", "sum", "avg", "mean", "min", "max", "median", "mode",
        "quantile_cont", "quantile_disc", "stddev", "stddev_samp", "stddev_pop", "variance",
        "string_agg", "bool_and", "bool_or", "first", "last", "arg_max", "arg_min",
        # numbers
        "round", "abs", "floor", "ceil", "ceiling", "trunc", "greatest", "least", "nullif",
        "ifnull", "sign",
        # dates (values are as of the build date; there is no clock function on this list)
        "date_trunc", "date_part", "datepart", "date_diff", "datediff", "date_add", "year",
        "month", "quarter", "week", "day", "dayofweek", "isodow", "monthname", "dayname",
        "strftime", "last_day", "make_date", "to_days", "to_months", "to_years", "to_weeks",
        # text
        "lower", "upper", "length", "concat", "trim", "contains", "starts_with", "ends_with",
        "replace", "left", "right", "substring", "split_part", "prefix", "suffix",
        # windows
        "rank", "dense_rank", "row_number", "percent_rank", "ntile", "lag", "lead",
    }
)  # fmt: skip

ALLOWED_EXPRESSIONS = frozenset(
    {
        "BETWEEN", "CASE", "CAST", "COLUMN_REF", "COMPARISON", "CONJUNCTION", "CONSTANT",
        "FUNCTION", "OPERATOR", "STAR", "SUBQUERY", "WINDOW", "TYPE", "COLLATE",
    }
)  # fmt: skip
ALLOWED_TABLE_REFS = frozenset({"BASE_TABLE", "JOIN", "SUBQUERY", "EMPTY"})
ALLOWED_QUERY_NODES = frozenset({"SELECT_NODE", "SET_OPERATION_NODE", "CTE_NODE"})


class Refused(ValueError):
    """The SQL broke a rule. The message says which, in words the model can act on."""


@dataclass
class _Walk:
    views: frozenset[str]
    ctes: set[str] = field(default_factory=set)
    tables: set[str] = field(default_factory=set)


def _parse(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict[str, Any]]:
    raw = con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()
    tree = json.loads(raw[0])
    if tree.get("error"):
        message = str(tree.get("error_message", ""))
        if "Only SELECT" in message:
            raise Refused("only a single read-only SELECT is allowed")
        raise Refused(f"the SQL does not parse: {message}")
    return tree["statements"]


def _collect_ctes(node: Any, walk: _Walk) -> None:
    if isinstance(node, dict):
        for entry in (node.get("cte_map") or {}).get("map", []):
            walk.ctes.add(str(entry["key"]).lower())
        for value in node.values():
            _collect_ctes(value, walk)
    elif isinstance(node, list):
        for value in node:
            _collect_ctes(value, walk)


def _check_table_ref(ref: dict[str, Any], walk: _Walk) -> None:
    ref_type = str(ref.get("type"))
    if ref_type not in ALLOWED_TABLE_REFS:
        raise Refused(f"{ref_type.lower().replace('_', ' ')} is not allowed in FROM")
    if ref.get("sample"):
        raise Refused("sampling is not allowed")
    if ref_type == "BASE_TABLE":
        name = str(ref.get("table_name", "")).lower()
        if ref.get("schema_name") or ref.get("catalog_name"):
            raise Refused(f"{name!r}: use the view name alone, without a schema")
        if ref.get("at_clause"):
            raise Refused("time travel (AT) is not allowed")
        if name not in walk.views and name not in walk.ctes:
            choices = ", ".join(sorted(walk.views))
            raise Refused(f"{name!r} is not an approved view; use one of {choices}")
        walk.tables.add(name)


def _check(node: Any, walk: _Walk) -> None:
    if isinstance(node, list):
        for value in node:
            _check(value, walk)
        return
    if not isinstance(node, dict):
        return
    kind = node.get("class")
    if kind is not None and kind not in ALLOWED_EXPRESSIONS:
        raise Refused(f"{kind.lower()} expressions are not allowed")
    if kind in ("FUNCTION", "WINDOW"):
        name = str(node.get("function_name", "")).lower()
        if node.get("schema") or node.get("catalog"):
            raise Refused(f"function {name!r} may not name a schema")
        if name not in ALLOWED_FUNCTIONS:
            raise Refused(f"function {name!r} is not allowed")
    node_type = node.get("type")
    if "from_table" in node or "select_list" in node:  # a query node
        if node_type not in ALLOWED_QUERY_NODES:
            raise Refused(f"{str(node_type).lower()} queries are not allowed")
        if node.get("sample"):
            raise Refused("sampling is not allowed")
    for key in ("from_table", "left", "right"):
        ref = node.get(key)
        if isinstance(ref, dict) and "class" not in ref:
            _check_table_ref(ref, walk)
    for value in node.values():
        _check(value, walk)


def check_sql(sql: str, views: frozenset[str] | set[str]) -> str:
    """Return the cleaned SQL if it passes every rule, else raise `Refused` saying why."""
    if not isinstance(sql, str) or not sql.strip():
        raise Refused("the SQL is empty")
    if len(sql) > MAX_SQL_CHARS:
        raise Refused(f"the SQL is longer than {MAX_SQL_CHARS} characters")
    if "\x00" in sql:
        raise Refused("the SQL contains a null character")
    cleaned = sql.strip().rstrip(";").strip()
    parser = duckdb.connect()
    try:
        statements = _parse(parser, cleaned)
    finally:
        parser.close()
    if len(statements) != 1:
        raise Refused("only one statement is allowed")
    walk = _Walk(views=frozenset(v.lower() for v in views))
    _collect_ctes(statements[0], walk)
    if walk.ctes & walk.views:
        raise Refused("a CTE may not reuse an approved view's name")
    _check(statements[0], walk)
    if not walk.tables - walk.ctes:
        raise Refused("the query must read at least one approved view")
    return cleaned


# ---------------------------------------------------------------- running a checked query


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


@dataclass(frozen=True)
class Result:
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool


class AskDatabase:
    """A sealed database over one company's marts: the approved views and nothing else to read.

    Marts are loaded into a `marts` schema the guard never lets a query name; the views live in
    `main`. External access is turned off and the configuration locked after loading, so a query
    cannot read a file, reach the network, or change a setting even if the guard missed it.
    """

    def __init__(self, marts_dir: Path, catalogue: Catalogue | None = None):
        self.catalogue = catalogue or load_catalogue()
        self.con = duckdb.connect()
        self.con.execute("SET TimeZone = 'UTC'")
        self.con.execute("CREATE SCHEMA marts")
        self.con.execute("SET search_path = 'marts'")
        for path in sorted(Path(marts_dir).glob("*.parquet")):
            # names and paths are the build's own mart files
            table = f"CREATE TABLE marts.{path.stem} AS SELECT * FROM read_parquet(?)"  # noqa: S608
            self.con.execute(table, [path.as_posix()])
        for view in self.catalogue.views.values():
            self.con.execute(f"CREATE VIEW main.{view.id} AS {view.sql}")  # reviewed yaml
        # views bind their mart names when a query runs, so the marts stay on the path; the guard
        # is what keeps a question from naming one
        self.con.execute("SET search_path = 'main,marts'")
        self.con.execute("SET enable_external_access = false")
        self.con.execute("SET autoinstall_known_extensions = false")
        self.con.execute("SET autoload_known_extensions = false")
        self.con.execute("SET lock_configuration = true")

    @property
    def views(self) -> frozenset[str]:
        return frozenset(self.catalogue.views)

    def run(self, sql: str, limit: int = ROW_LIMIT, timeout: float = TIMEOUT_SECONDS) -> Result:
        cleaned = check_sql(sql, self.views)
        wrapped = f"SELECT * FROM ({cleaned}) AS answer LIMIT {int(limit) + 1}"  # noqa: S608
        timer = threading.Timer(timeout, self.con.interrupt)
        timer.start()
        try:
            cur = self.con.execute(wrapped)
            rows = cur.fetchall()
        except duckdb.InterruptException as exc:
            raise Refused(f"the query took longer than {timeout:g} seconds") from exc
        except duckdb.Error as exc:
            raise Refused(f"the query failed: {str(exc).splitlines()[0]}") from exc
        finally:
            timer.cancel()
        columns = [d[0] for d in cur.description]
        return Result(
            sql=cleaned,
            columns=columns,
            rows=[[_plain(v) for v in r] for r in rows[:limit]],
            truncated=len(rows) > limit,
        )

    def period(self) -> dict[str, Any]:
        cur = self.con.execute("SELECT * FROM ask_period")
        cols = [d[0] for d in cur.description]
        return {c: _plain(v) for c, v in zip(cols, cur.fetchone(), strict=True)}

    def close(self) -> None:
        self.con.close()


# ---------------------------------------------------------------- the schema, for people and models


def schema_text(catalogue: Catalogue | None = None) -> str:
    """The approved views as the Analyst model sees them: names, purpose, columns."""
    catalogue = catalogue or load_catalogue()
    parts = []
    for view in catalogue.views.values():
        cols = "\n".join(f"  - {name}: {text}" for name, text in view.columns.items())
        parts.append(f"{view.id}: {view.description}\n{cols}")
    return "\n\n".join(parts)


def views_markdown(catalogue: Catalogue | None = None) -> str:
    """docs/architecture/ask-views.md, generated (`python -m scope_pipeline.ask --docs`)."""
    catalogue = catalogue or load_catalogue()
    lines = [
        "# Ask-your-data: approved views",
        "",
        "Generated from `data/metrics.yaml` by `python -m scope_pipeline.ask --docs`; do not edit",
        "by hand (a test fails when this file is out of date). The Analyst may read these views",
        "and nothing else (design 9.4, build plan 6.1). Each is one SELECT over the marts.",
        "",
    ]
    for view in catalogue.views.values():
        lines += [f"## `{view.id}`", "", view.description, "", "| Column | Meaning |", "|---|---|"]
        lines += [f"| `{name}` | {text} |" for name, text in view.columns.items()]
        lines += ["", "```sql", view.sql.strip(), "```", ""]
    return "\n".join(lines)


def hostile_cases(path: Path = HOSTILE_FILE) -> list[dict[str, str]]:
    return json.loads(Path(path).read_text())["cases"]


if __name__ == "__main__":
    import sys

    if "--docs" in sys.argv:
        from .ask_rules import WEB_FILE, write_browser_doc

        out = DATA_DIR.parent / "docs" / "architecture" / "ask-views.md"
        out.write_text(views_markdown())
        write_browser_doc()
        print(f"wrote {out} and {WEB_FILE}")
