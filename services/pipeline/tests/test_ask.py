"""Ask-your-data views and SQL guard (build plan 6.1, 6.2)."""

from __future__ import annotations

import pytest
from pipeline_fixtures import ORGS

from scope_pipeline import ask
from scope_pipeline.ask import AskDatabase, Refused, check_sql
from scope_pipeline.metrics import load
from scope_pipeline.paths import DATA_DIR

HOSTILE = ask.hostile_cases()
ALLOWED = __import__("json").loads(ask.HOSTILE_FILE.read_text())["allowed"]
VIEWS = frozenset(load().views)


def _sql(case: dict[str, str]) -> str:
    return case["sql"].replace("__PAD__", "x" * ask.MAX_SQL_CHARS)


@pytest.fixture(scope="module")
def db(demo):
    database = AskDatabase(demo / ORGS[0] / "marts")
    yield database
    database.close()


# ---------------------------------------------------------------- 6.1 views


def test_every_view_runs_and_returns_its_documented_columns(db):
    for view in load().views.values():
        result = db.run(f"SELECT * FROM {view.id}")  # noqa: S608
        assert result.columns == list(view.columns), view.id


def test_views_doc_is_generated_from_metrics_yaml():
    doc = (DATA_DIR.parent / "docs" / "architecture" / "ask-views.md").read_text()
    assert doc == ask.views_markdown(), "run: python -m scope_pipeline.ask --docs"


def test_schema_text_names_every_view_and_column():
    text = ask.schema_text()
    for view in load().views.values():
        assert view.id in text
        for column in view.columns:
            assert f"- {column}:" in text


def test_views_are_exported_to_the_browser(demo):
    exported = __import__("json").loads((demo / "metrics.json").read_text())
    assert [v["id"] for v in exported["views"]] == list(load().views)


# ---------------------------------------------------------------- 6.2 guard


@pytest.mark.parametrize("case", HOSTILE, ids=[c["name"] for c in HOSTILE])
def test_hostile_sql_is_refused(case):
    with pytest.raises(Refused):
        check_sql(_sql(case), VIEWS)


@pytest.mark.parametrize("case", HOSTILE, ids=[c["name"] for c in HOSTILE])
def test_hostile_sql_never_runs(db, case):
    with pytest.raises(Refused):
        db.run(_sql(case))


@pytest.mark.parametrize("sql", ALLOWED)
def test_ordinary_questions_pass(db, sql):
    result = db.run(sql)
    assert result.columns


def test_refusal_says_how_to_fix_it():
    with pytest.raises(Refused, match="use one of ask_clients"):
        check_sql("SELECT * FROM deals", VIEWS)


def test_rows_are_capped(db):
    result = db.run("SELECT * FROM ask_deals", limit=5)
    assert len(result.rows) == 5 and result.truncated


def test_a_slow_query_is_stopped(db):
    slow = (
        "SELECT count(*) FROM ask_deals a, ask_deals b, ask_deals c, ask_deals d, ask_deals e "
        "WHERE a.amount + b.amount + c.amount + d.amount + e.amount > 0"
    )
    with pytest.raises(Refused, match="longer than"):
        db.run(slow, timeout=0.2)
    assert db.run("SELECT count(*) FROM ask_deals").rows  # the connection still works


def test_the_box_has_no_external_access_even_if_the_guard_missed(db):
    import duckdb

    with pytest.raises(duckdb.Error):
        db.con.execute("SELECT * FROM read_csv('/etc/passwd')")
    with pytest.raises(duckdb.Error):
        db.con.execute("SET enable_external_access = true")


# ---------------------------------------------------------------- 6.3 rule answers and benchmark

import yaml  # noqa: E402

from scope_pipeline import ask_rules  # noqa: E402
from scope_pipeline.metrics import marts_connection  # noqa: E402

BENCHMARK = yaml.safe_load(ask_rules.BENCHMARK_FILE.read_text())["questions"]


def test_the_benchmark_has_twenty_questions():
    assert len(BENCHMARK) == 20
    assert len({q["question"] for q in BENCHMARK}) == 20


def test_every_rule_passes_the_guard(db):
    for rule in ask_rules.load_rules():
        assert db.run(rule.sql).columns, rule.id


@pytest.mark.parametrize("item", BENCHMARK, ids=[q["rule"] for q in BENCHMARK])
def test_benchmark_question_picks_its_rule(item):
    rule = ask_rules.match(item["question"])
    assert rule is not None and rule.id == item["rule"], item["question"]


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) < 0.005


@pytest.mark.parametrize("org", ORGS)
def test_benchmark_answers_are_correct_for_every_company(demo, org):
    db = AskDatabase(demo / org / "marts")
    check = marts_connection(demo / org / "marts")
    catalogue = load()
    wrong = []
    try:
        for item in BENCHMARK:
            got = ask_rules.answer(db, item["question"])
            if "metric" in item["check"]:
                want = catalogue.value(check, item["check"]["metric"])
            else:
                want = check.execute(item["check"]["sql"]).fetchone()[0]
            if got is None or not _close(got["figure"], want):
                wrong.append((item["question"], got and got["figure"], want))
            assert got and got["sql"] and got["period"]
    finally:
        db.close()
        check.close()
    assert not wrong, wrong


def test_a_question_no_rule_knows_returns_none(db):
    assert ask_rules.match("What colour is the office carpet?") is None
    assert ask_rules.answer(db, "What colour is the office carpet?") is None


def test_the_browser_file_is_generated_and_current():
    current = __import__("json").loads(ask_rules.WEB_FILE.read_text())
    assert current == ask_rules.browser_doc(), "run: python -m scope_pipeline.ask --docs"
    assert current["examples"] and len(current["benchmark"]) == 20


def test_demo_build_writes_benchmark_answers(demo):
    for org in ORGS:
        answers = __import__("json").loads((demo / org / "ask-answers.json").read_text())
        assert [a["rule"] for a in answers] == [q["rule"] for q in BENCHMARK]
