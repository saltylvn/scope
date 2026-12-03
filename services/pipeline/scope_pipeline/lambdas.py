"""Lambda entry points for the nightly pipeline (build plan 3.3-3.5).

Step Functions runs them in order: sync -> transform -> metrics -> notify. Each step records
its run in the operational table, so Settings can show system health (3.8).

Environment (set by the CDK stack):
    DATA_BUCKET   the lake bucket          TABLE_NAME   the operational table
    ORG_ID        this deployment's org    COMPANY_NAME shown in the app
    CONNECTORS    JSON list, validated by the connector registry (3.10)
    TOPIC_ARN     SNS topic for the run summary (optional)
    WORK_DIR      scratch space, default /tmp/scope
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3

from scope_common.model import Goal
from scope_common.settings import OrgSettings
from scope_common.store import OpsStore
from scope_connectors.mapping import map_company
from scope_connectors.registry import resolve_options, validate

from .demo import demo_goals, write_insights, write_readiness, write_reviews, write_snapshot
from .lake import Lake
from .metrics import load as load_metrics
from .sync import sync_connector
from .transform import BuildInfo, build

log = logging.getLogger("scope.pipeline")
log.setLevel(logging.INFO)


# ------------------------------------------------------------------ context


class Context:
    """Everything a step needs, built from the environment once per cold start."""

    def __init__(self, env: dict[str, str] | None = None, *, s3=None, dynamodb=None, sns=None):
        env = dict(os.environ if env is None else env)
        self.env = env
        self.org = env["ORG_ID"]
        self.company_name = env.get("COMPANY_NAME", self.org)
        self.lake = Lake(env["DATA_BUCKET"], s3)
        table = (dynamodb or boto3.resource("dynamodb")).Table(env["TABLE_NAME"])
        self.store = OpsStore(table, self.org)
        self.topic = env.get("TOPIC_ARN") or None
        self.sns = sns
        self.work = Path(env.get("WORK_DIR", "/tmp/scope"))  # noqa: S108 (Lambda's only writable dir)

    def connectors(self):
        options_env = {**self.env, "SEED_DIR": str(self.work / "seed")}
        config = json.loads(self.env.get("CONNECTORS", "[]"))
        for entry in config:
            entry["options"] = resolve_options(entry.get("options", {}), options_env)
        return validate(config)

    def fresh(self, name: str) -> Path:
        path = self.work / name
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True)
        return path


def _log(event: str, **fields: Any) -> None:
    log.info(json.dumps({"event": event, **fields}, default=str))


def _timed(ctx: Context, component: str, step: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    started = datetime.now(UTC)
    ctx.store.record_run(component, "running", started)
    t0 = time.monotonic()
    try:
        detail = step()
    except Exception as exc:
        ctx.store.record_run(
            component, "failed", started, datetime.now(UTC), {"error": type(exc).__name__}
        )
        _log(f"{component}.failed", org=ctx.org, error=repr(exc))
        raise
    detail["seconds"] = round(time.monotonic() - t0, 2)
    ctx.store.record_run(component, "succeeded", started, datetime.now(UTC), detail)
    _log(f"{component}.succeeded", org=ctx.org, **detail)
    return {"component": component, **detail}


def _today(event: dict[str, Any] | None) -> date:
    """The run's date: from the scheduler's time (`2026-12-02T10:23:00Z`), a date, or now."""
    given = (event or {}).get("today")
    return date.fromisoformat(given[:10]) if given else datetime.now(UTC).date()


# ------------------------------------------------------------------ steps


def run_sync(ctx: Context, today: date) -> dict[str, Any]:
    def step():
        configured = ctx.connectors()
        if not configured:
            raise ValueError("no connectors are configured")
        if any(c.spec.type == "fixture" for c in configured):
            from scope_seed import generate

            seed = ctx.fresh("seed")
            generate(seed=42, today=today, out=seed)
        records: dict[str, int] = {}
        for c in configured:
            records.update(sync_connector(c, ctx.store, ctx.lake, today).records)
        return {"records": sum(records.values()), "objects": len(records)}

    return _timed(ctx, "sync", step)


def _goals(ctx: Context, tables, today: date) -> list[Goal]:
    stored = ctx.store.goals()
    if stored:
        synced = datetime.combine(today, datetime.min.time(), tzinfo=UTC)
        return [
            Goal(
                org_id=ctx.org,
                source_system="scope",
                source_id=f"goal-{g['period']}-{g['metric']}",
                synced_at=synced,
                period=g["period"],
                metric=g["metric"],
                target=Decimal(str(g["target"])),
                owner_id=g.get("owner_id"),
            )
            for g in stored
        ]
    # No goals entered yet (Settings arrives in 4.1): a seeded deployment gets the demo's goal.
    if any(c.spec.type == "fixture" for c in ctx.connectors()):
        return demo_goals(tables, ctx.org, today)
    return []


def run_transform(ctx: Context, today: date) -> dict[str, Any]:
    def step():
        company = ctx.fresh("company") / ctx.org
        n = ctx.lake.download("raw/", company / "raw")
        if not n:
            raise FileNotFoundError("raw/ is empty: run sync first")
        synced = datetime.combine(today, datetime.min.time(), tzinfo=UTC)
        tables = map_company(company, synced)
        tables["goals"] = _goals(ctx, tables, today)
        source = next(p.name for p in (company / "raw").iterdir() if p.is_dir())
        out = ctx.fresh("out")
        settings = OrgSettings.from_store(ctx.store.settings(), ctx.env.get("TIME_ZONE"))
        con = build(tables, BuildInfo(ctx.org, ctx.company_name, source, today, settings), out)
        con.close()
        uploaded = ctx.lake.upload(out / "curated", "curated", "*.parquet")
        uploaded += ctx.lake.upload(out / "marts", "marts", "*.parquet")
        uploaded += ctx.lake.upload(out / "marts", "marts", "*.arrow")
        return {"raw_files": n, "files_written": len(uploaded)}

    return _timed(ctx, "transform", step)


def run_metrics(ctx: Context, today: date) -> dict[str, Any]:
    def step():
        company = ctx.fresh("metrics")
        ctx.lake.download("marts/", company / "marts")
        snapshot = write_snapshot(company, today)
        reviews = write_reviews(company)
        insights = write_insights(company, snapshot, reviews)
        for review in reviews:
            ctx.store.put_review(review)
        ctx.store.put_insights(insights["as_of"], insights["cards"])
        readiness = write_readiness(company, snapshot["as_of"])
        ctx.store.put_readiness(readiness)
        catalogue = company / "metrics.json"
        load_metrics().export_json(catalogue)
        companies = [{"org_id": ctx.org, "company_name": ctx.company_name}]
        ctx.lake.put(
            "app/snapshot.json", (company / "snapshot.json").read_bytes(), "application/json"
        )
        ctx.lake.put("app/metrics.json", catalogue.read_bytes(), "application/json")
        for name in ("reviews.json", "insights.json", "readiness.json"):
            ctx.lake.put(f"app/{name}", (company / name).read_bytes(), "application/json")
        ctx.lake.put("app/companies.json", json.dumps(companies).encode(), "application/json")
        return {
            "metrics": len(snapshot["metrics"]),
            "as_of": snapshot["as_of"],
            "insights": len(insights["cards"]),
            "reviews": len(reviews),
            "readiness": readiness["score"],
        }

    return _timed(ctx, "metrics", step)


def run_notify(ctx: Context, results: list[dict[str, Any]]) -> dict[str, Any]:
    def step():
        lines = [f"Scope nightly run for {ctx.company_name}: all steps succeeded."]
        for r in results:
            extras = ", ".join(f"{k} {v}" for k, v in r.items() if k != "component")
            lines.append(f"- {r.get('component', '?')}: {extras}")
        if ctx.topic:
            (ctx.sns or boto3.client("sns")).publish(
                TopicArn=ctx.topic, Subject="Scope nightly run", Message="\n".join(lines)
            )
        return {"notified": bool(ctx.topic)}

    return _timed(ctx, "notify", step)


# ------------------------------------------------------------------ Lambda handlers

_CTX: Context | None = None


def _ctx() -> Context:
    global _CTX
    if _CTX is None:
        _CTX = Context()
    return _CTX


def sync_handler(event, _context):
    return run_sync(_ctx(), _today(event))


def transform_handler(event, _context):
    return run_transform(_ctx(), _today(event))


def metrics_handler(event, _context):
    return run_metrics(_ctx(), _today(event))


def notify_handler(event, _context):
    return run_notify(_ctx(), (event or {}).get("results", []))
