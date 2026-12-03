"""Proposed actions and the approval path (build plan 5.4 and 5.5, design 9.3).

Anything that would change an outside system is a *proposed action*: what will change, why, and
a preview. Agents can only create proposals. A named person approves, rejects or edits one; only
an approved action reaches `execute_write`, which re-reads the action from the store rather than
trusting the caller's copy. Every proposal, decision and result goes to the audit log with who
and when.

Statuses: pending -> approved | rejected; approved -> executed | failed. `act_automatically`
approves on the agent's behalf only for low-risk internal kinds, and only when the deployment
has switched that on for the agent (design 9.3).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Literal

from botocore.exceptions import ClientError
from pydantic import BaseModel, ConfigDict, Field

from scope_common.store import OpsStore

ActionKind = Literal["create_task", "draft_email", "update_close_date", "notify_owner"]
Status = Literal["pending", "approved", "rejected", "executed", "failed"]
TargetType = Literal["deal", "lead", "client", "contact"]

# Internal reminders only: nothing a customer sees and nothing that changes a deal's numbers.
LOW_RISK: frozenset[str] = frozenset({"create_task", "notify_owner"})
EDITABLE = ("title", "preview", "reason")


class ActionError(RuntimeError):
    """A decision or write that the approval rules do not allow. The message says why."""


class NotApproved(ActionError):
    """`execute_write` was called for an action no person approved."""


class Target(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: TargetType
    id: str = Field(min_length=1, max_length=120)
    name: str = Field(default="", max_length=200)


class Proposal(BaseModel):
    """What an agent (or a rule fallback) asks for. Validated before it is stored."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ActionKind
    target: Target
    title: str = Field(min_length=3, max_length=160)
    preview: str = Field(min_length=1, max_length=2000)
    reason: str = Field(min_length=3, max_length=500)


def _iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


Writer = Callable[[dict[str, Any]], dict[str, Any]]


class Approvals:
    """The approval queue for one org."""

    def __init__(self, store: OpsStore, clock: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.store = store
        self.clock = clock

    # ------------------------------------------------------------ propose

    def propose(
        self,
        proposal: Proposal,
        *,
        agent_id: str,
        run_id: str,
        minutes_saved: float,
        auto_approve: bool = False,
    ) -> dict[str, Any]:
        open_one = self.open_for(agent_id, proposal.kind, proposal.target.id)
        if open_one is not None:
            # Hourly and nightly agents see the same records again; one open proposal per
            # record and kind is enough.
            return open_one
        now = self.clock()
        action_id = uuid.uuid4().hex
        body = {
            **proposal.model_dump(),
            "agent_id": agent_id,
            "run_id": run_id,
            "created_at": _iso(now),
            "minutes_saved": minutes_saved,
            "history": [{"event": "proposed", "by": f"agent:{agent_id}", "at": _iso(now)}],
        }
        self.store.put_action(action_id, "pending", now, body, create=True)
        self.store.audit(
            "action.proposed",
            f"agent:{agent_id}",
            {"action": action_id, "kind": proposal.kind, "run": run_id},
        )
        if auto_approve and proposal.kind in LOW_RISK:
            return self._decide(action_id, "approved", f"agent:{agent_id}", "low-risk, automatic")
        return self.get(action_id)

    # ------------------------------------------------------------ read

    def get(self, action_id: str) -> dict[str, Any]:
        action = self.store.action(action_id)
        if action is None:
            raise ActionError(f"no action {action_id}")
        return action

    def open_for(self, agent_id: str, kind: str, target_id: str) -> dict[str, Any] | None:
        for a in self.store.actions("pending"):
            if (a.get("agent_id"), a.get("kind"), a.get("target", {}).get("id")) == (
                agent_id,
                kind,
                target_id,
            ):
                return a
        return None

    def queue(self, status: Status = "pending") -> list[dict[str, Any]]:
        return self.store.actions(status)

    # ------------------------------------------------------------ decide

    def approve(self, action_id: str, actor: str, note: str = "") -> dict[str, Any]:
        return self._decide(action_id, "approved", actor, note)

    def reject(self, action_id: str, actor: str, note: str = "") -> dict[str, Any]:
        return self._decide(action_id, "rejected", actor, note)

    def edit(self, action_id: str, actor: str, changes: dict[str, str]) -> dict[str, Any]:
        """Change a pending proposal's wording before approving it. The kind and target cannot
        change: a different change is a different proposal."""
        unknown = set(changes) - set(EDITABLE)
        if unknown:
            raise ActionError(f"only {', '.join(EDITABLE)} can be edited, not {sorted(unknown)}")
        action = self.get(action_id)
        if action["status"] != "pending":
            raise ActionError(f"action is {action['status']}; only pending actions can be edited")
        merged = Proposal.model_validate(
            {k: action[k] for k in ("kind", "target", "title", "preview", "reason")} | changes
        )
        return self._write(
            action, "pending", actor, "edited", {**merged.model_dump(), "edited_by": actor}
        )

    def _decide(self, action_id: str, to: Status, actor: str, note: str) -> dict[str, Any]:
        action = self.get(action_id)
        if action["status"] != "pending":
            raise ActionError(f"action is already {action['status']}")
        return self._write(
            action,
            to,
            actor,
            to,
            {"decided_by": actor, "decided_at": _iso(self.clock()), "decision_note": note},
        )

    def _write(
        self, action: dict, to: str, actor: str, event: str, changes: dict
    ) -> dict[str, Any]:
        now = self.clock()
        history = [*action.get("history", []), {"event": event, "by": actor, "at": _iso(now)}]
        body = (
            {k: v for k, v in action.items() if k not in ("id", "status")}
            | changes
            | {"history": history}
        )
        created = datetime.fromisoformat(action["created_at"].replace("Z", "+00:00"))
        try:
            self.store.put_action(action["id"], to, created, body, expected_status=action["status"])
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise ActionError("someone else decided this action first; reload it") from exc
            raise
        self.store.audit(f"action.{event}", actor, {"action": action["id"], "to": to})
        return self.get(action["id"])

    # ------------------------------------------------------------ write

    def execute_write(self, action_id: str, writer: Writer, actor: str) -> dict[str, Any]:
        """The only door to an outside system. Refuses anything not approved by a person (or
        approved automatically under the low-risk rule)."""
        action = self.store.action(action_id)
        if action is None or action["status"] != "approved":
            status = action["status"] if action else "missing"
            self.store.audit("action.write_refused", actor, {"action": action_id, "status": status})
            raise NotApproved(f"action {action_id} is {status}; only approved actions run")
        try:
            result = writer({k: action[k] for k in ("id", "kind", "target", "title", "preview")})
        except Exception as exc:
            self._write(action, "failed", actor, "failed", {"error": type(exc).__name__})
            raise
        return self._write(action, "executed", actor, "executed", {"result": result})
