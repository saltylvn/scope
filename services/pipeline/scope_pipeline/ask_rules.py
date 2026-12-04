"""Rule answers for ask-your-data (build plan 6.3): rules first, the Analyst model on top.

`data/ask/questions.yaml` holds the reviewed questions; `match` picks one for a question in
plain words, and `answer` runs its SQL through the guard (`ask.AskDatabase`). The browser runs
the same matcher (`apps/web/src/data/askRules.ts`) on the same file, exported to
`dist/demo/ask.json`, and the 20-question benchmark (`data/ask/benchmark.yaml`) checks both.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .ask import AskDatabase
from .paths import DATA_DIR

RULES_FILE = DATA_DIR / "ask" / "questions.yaml"
BENCHMARK_FILE = DATA_DIR / "ask" / "benchmark.yaml"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str
    unit: Literal["usd", "percent", "count", "minutes"]
    kind: Literal["value", "list"]
    figure: Literal["first", "count"] | None = None
    period: str
    match: list[list[str]]
    sql: str


class RulesFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1]
    rules: list[Rule]


@cache
def load_rules(path: Path = RULES_FILE) -> tuple[Rule, ...]:
    rules = RulesFile.model_validate(yaml.safe_load(Path(path).read_text())).rules
    if len({r.id for r in rules}) != len(rules):
        raise ValueError("rule ids must be unique")
    for r in rules:
        if r.kind == "list" and r.figure is None:
            raise ValueError(f"{r.id}: a list rule needs `figure: first` or `figure: count`")
    return tuple(rules)


def words(question: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]+", " ", question.lower().replace("'", "")).split()


def _has(found: list[str], term: str) -> bool:
    if term.endswith("*"):
        return any(w.startswith(term[:-1]) for w in found)
    return term in found


def match(question: str, rules: tuple[Rule, ...] | None = None) -> Rule | None:
    """The rule whose matching group has the most words; ties go to the rule listed first."""
    found = words(question)
    best: tuple[int, int] | None = None
    chosen = None
    for index, rule in enumerate(rules or load_rules()):
        for group in rule.match:
            if all(_has(found, term) for term in group):
                score = (len(group), -index)
                if best is None or score > best:
                    best, chosen = score, rule
    return chosen


def period_text(rule: Rule, period: dict[str, Any]) -> str:
    return rule.period.format(**{k: str(v) for k, v in period.items()})


def answer(db: AskDatabase, question: str, rule: Rule | None = None) -> dict[str, Any] | None:
    """Answer from a rule, or None when no rule matches (the Analyst's turn)."""
    rule = rule or match(question)
    if rule is None:
        return None
    result = db.run(rule.sql)
    if rule.kind == "value" or rule.figure == "first":
        figure = result.rows[0][result.columns.index("value")] if result.rows else None
    else:
        figure = len(result.rows)
    return {
        "question": question,
        "source": "rules",
        "rule": rule.id,
        "label": rule.label,
        "unit": "count" if rule.kind == "list" and rule.figure == "count" else rule.unit,
        "figure": figure,
        "period": period_text(rule, db.period()),
        "sql": result.sql,
        "columns": result.columns,
        "rows": result.rows if rule.kind == "list" else [],
    }


def export_json(path: Path) -> None:
    """The rules for the browser, plus the benchmark's questions as worked examples."""
    bench = yaml.safe_load(BENCHMARK_FILE.read_text())
    examples = [q["question"] for q in bench["questions"] if q.get("example")]
    doc = {
        "version": 1,
        "rules": [r.model_dump() for r in load_rules()],
        "examples": examples,
    }
    Path(path).write_text(json.dumps(doc, indent=2) + "\n")
