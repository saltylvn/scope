"""The connector interface (design section 7).

Every CRM is reached through one `CrmConnector`. The read path (`check_access`, `pull`) feeds
sync. The write path is split in two so that nothing changes a CRM without a person approving
it: `propose_write` only previews, and `execute_write` accepts nothing but an `ApprovedAction`
whose approval still matches the action it was given for.
"""

from __future__ import annotations

import base64
import hashlib
import json
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

ActionType = Literal["create_task", "create_note", "update_deal"]


class NotApproved(Exception):  # noqa: N818 (reads naturally at the call site)
    """Raised when a write is attempted without a valid, unused human approval."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ObjectAccess(_Frozen):
    read: bool
    write: bool


class AccessReport(_Frozen):
    source_system: str
    objects: dict[str, ObjectAccess]
    missing: list[str] = Field(default_factory=list)


class Page(_Frozen):
    records: list[dict[str, Any]]
    next_cursor: str | None
    has_more: bool


class ProposedAction(_Frozen):
    id: str
    type: ActionType
    target_object: str
    target_id: str
    changes: dict[str, Any]
    reason: str
    proposed_by: str

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()


class Preview(_Frozen):
    action_id: str
    summary: str
    before: dict[str, Any] | None
    after: dict[str, Any]


class ApprovedAction(_Frozen):
    action: ProposedAction
    decision: Literal["approved", "rejected"]
    approved_by: str
    approved_at: AwareDatetime
    fingerprint: str

    @classmethod
    def approve(cls, action: ProposedAction, approved_by: str, approved_at: datetime) -> Self:
        if not approved_by.strip():
            raise ValueError("an approval must name the person who approved it")
        if approved_at.tzinfo is None or approved_at > datetime.now(UTC):
            raise ValueError("an approval needs a real, timezone-aware time that has passed")
        return cls(
            action=action,
            decision="approved",
            approved_by=approved_by,
            approved_at=approved_at,
            fingerprint=action.fingerprint(),
        )

    def check(self) -> None:
        """Raise NotApproved unless this is an approval of exactly this action."""
        if self.decision != "approved":
            raise NotApproved(f"action {self.action.id} was {self.decision}")
        if self.fingerprint != self.action.fingerprint():
            raise NotApproved(f"action {self.action.id} changed after it was approved")


class WriteResult(_Frozen):
    ok: bool
    action_id: str
    approved_by: str
    executed_at: AwareDatetime
    external_id: str | None


# ---------------------------------------------------------------- cursors


def encode_cursor(key: tuple[str, str]) -> str:
    raw = json.dumps({"v": 1, "after": list(key)}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode()


def decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        modified, rid = data["after"]
        if data["v"] != 1 or not isinstance(modified, str) or not isinstance(rid, str):
            raise ValueError
        return modified, rid
    except Exception as exc:
        raise ValueError(f"unreadable cursor: {cursor!r}") from exc


# ---------------------------------------------------------------- interface


class CrmConnector(ABC):
    source_system: str
    objects: tuple[str, ...]
    deal_object: str
    activity_object: str

    @abstractmethod
    def check_access(self) -> AccessReport:
        """Which objects the credentials can read and write."""

    @abstractmethod
    def pull(self, obj: str, since_cursor: str | None, limit: int = 100) -> Page:
        """One page of records changed after the cursor, oldest first. The last page's cursor
        is the starting point for the next incremental pull."""

    @abstractmethod
    def record_id(self, obj: str, record: dict[str, Any]) -> str:
        """The source system's id for a raw record."""

    @abstractmethod
    def propose_write(self, action: ProposedAction) -> Preview:
        """What would change. Never changes anything."""

    @abstractmethod
    def execute_write(self, approved: ApprovedAction) -> WriteResult:
        """Apply an approved action. Must call `approved.check()` first and refuse replays."""
