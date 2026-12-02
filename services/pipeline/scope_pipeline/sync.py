"""Sync: run each configured connector into `raw/` (build plan 3.4, design 6.5).

Version 1 takes a full snapshot each run: every record of every object, paged through the
connector's keyset cursor, into today's `dt=` partition. The mapping reads the newest partition
of each object, so a snapshot is always self-contained, and the 90-day lifecycle rule removes
old ones.

A run is resumable: after each page the cursor and part number are saved, so a run that stops
(a Lambda timeout, a rate limit) picks up where it left off on the same day instead of starting
again. A finished object is not pulled twice in one day.

Foresight: incremental "modified since" pulls (design 6.5) arrive with the live CRMs in Phase 9,
when record counts make full snapshots slow. The cursor saved here is the same keyset cursor
they will start from, so that change adds a merge step and does not change this loop.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass, field
from datetime import date

from scope_common.store import OpsStore
from scope_connectors.registry import ConfiguredConnector

from .lake import Lake

PAGE_SIZE = 500


@dataclass
class SyncReport:
    records: dict[str, int] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(self.records.values())


def _partition(source: str, obj: str, day: date) -> str:
    return f"raw/{source}/{obj}/dt={day.isoformat()}/"


def sync_connector(
    configured: ConfiguredConnector,
    store: OpsStore,
    lake: Lake,
    today: date,
    page_size: int = PAGE_SIZE,
    max_pages: int | None = None,
) -> SyncReport:
    """Pull every object of one connector. `max_pages` stops early (tests use it to simulate a
    run that is cut off); the next call resumes."""
    connector = configured.build()
    report = SyncReport()
    pages_left = max_pages
    for obj in connector.objects:
        key = f"{configured.name}:{obj}"
        state = json.loads(store.cursor(configured.name, obj) or "null")
        prefix = _partition(connector.source_system, obj, today)
        if state and state["dt"] == today.isoformat():
            if state["done"]:
                report.skipped.append(key)
                continue
        else:
            # A new day, or no state: start a fresh snapshot and drop any half-written one.
            lake.delete(lake.keys(prefix))
            state = {"dt": today.isoformat(), "cursor": None, "part": 0, "done": False, "n": 0}
        while True:
            if pages_left is not None:
                if pages_left == 0:
                    report.records[key] = state["n"]
                    return report
                pages_left -= 1
            page = connector.pull(obj, state["cursor"], limit=page_size)
            if page.records:
                body = "\n".join(json.dumps(r, separators=(",", ":")) for r in page.records)
                lake.put(
                    f"{prefix}part-{state['part']:05d}.json.gz",
                    gzip.compress(body.encode() + b"\n", mtime=0),
                    "application/gzip",
                )
                state["part"] += 1
                state["n"] += len(page.records)
            state["cursor"] = page.next_cursor
            state["done"] = not page.has_more
            store.put_cursor(configured.name, obj, json.dumps(state))
            if state["done"]:
                break
        report.records[key] = state["n"]
    return report
