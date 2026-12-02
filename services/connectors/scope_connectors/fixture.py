"""A connector that serves the seed generator's raw files as if they came from the CRM.

The demo and every automated test use it. Writes are recorded in memory and never touch the
files.
"""

from __future__ import annotations

import bisect
import gzip
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .base import (
    AccessReport,
    ApprovedAction,
    CrmConnector,
    NotApproved,
    ObjectAccess,
    Page,
    Preview,
    ProposedAction,
    WriteResult,
    decode_cursor,
    encode_cursor,
)

SHAPES = {
    "hubspot": {
        "deal_object": "deals",
        "activity_object": "emails",
        "writable": {"deals", "tasks", "notes"},
        "modified": ("updatedAt",),
    },
    "pipedrive": {
        "deal_object": "deals",
        "activity_object": "activities",
        "writable": {"deals", "activities"},
        "modified": ("update_time", "marked_as_done_time", "add_time", "timestamp", "created"),
    },
}


class FixtureConnector(CrmConnector):
    def __init__(self, company_dir: Path):
        company_dir = Path(company_dir)
        truth = company_dir / "truth.json"
        if not truth.exists():
            raise FileNotFoundError(f"no seeded company at {company_dir}")
        self.source_system = json.loads(truth.read_text())["source_system"]
        shape = SHAPES[self.source_system]
        self.deal_object = shape["deal_object"]
        self.activity_object = shape["activity_object"]
        self._writable = shape["writable"]
        self._modified_fields = shape["modified"]
        self._root = company_dir / "raw" / self.source_system
        self.objects = tuple(sorted(p.name for p in self._root.iterdir() if p.is_dir()))
        self._cache: dict[str, tuple[list[tuple[str, str]], list[dict]]] = {}
        self.writes: list[dict[str, Any]] = []
        self._executed: set[str] = set()

    # ------------------------------------------------------------ read path

    def record_id(self, obj: str, record: dict[str, Any]) -> str:
        rid = record["id"] if "id" in record else record["data"]["id"]
        return str(rid)

    def _key(self, obj: str, record: dict[str, Any]) -> tuple[str, str]:
        modified = next((record[f] for f in self._modified_fields if record.get(f)), "")
        return modified, self.record_id(obj, record).zfill(24)

    def _load(self, obj: str) -> tuple[list[tuple[str, str]], list[dict]]:
        if obj not in self.objects:
            raise KeyError(f"{self.source_system} has no object {obj!r}")
        if obj not in self._cache:
            rows = []
            for f in sorted((self._root / obj).glob("dt=*/*.json.gz")):
                rows += [json.loads(line) for line in gzip.decompress(f.read_bytes()).splitlines()]
            rows.sort(key=lambda r: self._key(obj, r))
            self._cache[obj] = ([self._key(obj, r) for r in rows], rows)
        return self._cache[obj]

    def count(self, obj: str) -> int:
        """Contract-test hook: how many records the object holds."""
        return len(self._load(obj)[1])

    def any_id(self, obj: str) -> str:
        """Contract-test hook: a real record id to aim a write at."""
        return self.record_id(obj, self._load(obj)[1][0])

    def check_access(self) -> AccessReport:
        return AccessReport(
            source_system=self.source_system,
            objects={o: ObjectAccess(read=True, write=o in self._writable) for o in self.objects},
        )

    def pull(self, obj: str, since_cursor: str | None, limit: int = 100) -> Page:
        keys, rows = self._load(obj)
        start = (
            0 if since_cursor is None else bisect.bisect_right(keys, decode_cursor(since_cursor))
        )
        page = rows[start : start + limit]
        end = start + len(page)
        next_cursor = encode_cursor(keys[end - 1]) if page else since_cursor
        return Page(records=page, next_cursor=next_cursor, has_more=end < len(rows))

    # ------------------------------------------------------------ write path

    def _find(self, obj: str, rid: str) -> dict[str, Any]:
        for r in self._load(obj)[1]:
            if self.record_id(obj, r) == rid:
                return r
        raise KeyError(f"{obj} {rid} not found")

    def propose_write(self, action: ProposedAction) -> Preview:
        target = self._find(action.target_object, action.target_id)
        before = None
        if action.type == "update_deal":
            fields = target.get("properties", target)
            before = {k: fields.get(k) for k in action.changes}
        verb = {
            "create_task": "Create a task on",
            "create_note": "Add a note to",
            "update_deal": "Update",
        }[action.type]
        return Preview(
            action_id=action.id,
            summary=f"{verb} {action.target_object} {action.target_id}",
            before=before,
            after=dict(action.changes),
        )

    def execute_write(self, approved: ApprovedAction) -> WriteResult:
        if not isinstance(approved, ApprovedAction):
            raise NotApproved("execute_write only accepts an ApprovedAction")
        approved.check()
        action = approved.action
        if action.id in self._executed:
            raise NotApproved(f"action {action.id} has already been carried out")
        self._find(action.target_object, action.target_id)
        self._executed.add(action.id)
        self.writes.append(
            {
                "action": action.model_dump(),
                "approved_by": approved.approved_by,
                "approved_at": approved.approved_at.isoformat(),
            }
        )
        return WriteResult(
            ok=True,
            action_id=action.id,
            approved_by=approved.approved_by,
            executed_at=datetime.now(UTC),
            external_id=f"fixture-{len(self.writes)}",
        )
