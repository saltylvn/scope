"""The approval path (build plan 5.4 and 5.5, design 9.3)."""

from __future__ import annotations

import pytest

from scope_agents.actions import ActionError, Approvals, NotApproved, Proposal

P = Proposal(
    kind="create_task",
    target={"type": "deal", "id": "d1", "name": "Acme"},
    title="Follow up on Acme",
    preview="Call Acme about the renewal.",
    reason="No activity in 40 days.",
)


def propose(store, proposal=P, **kw):
    return Approvals(store).propose(
        proposal, agent_id="pipeline_hygiene", run_id="r1", minutes_saved=6, **kw
    )


def test_proposals_start_pending_and_are_audited(store):
    a = propose(store)
    assert a["status"] == "pending" and a["minutes_saved"] == 6
    month = a["created_at"][:7]
    assert [e["event"] for e in store.audit_log(month)] == ["action.proposed"]
    assert [x["id"] for x in Approvals(store).queue()] == [a["id"]]


def test_execute_write_rejects_unapproved_actions(store):
    a = propose(store)
    calls = []
    with pytest.raises(NotApproved):
        Approvals(store).execute_write(a["id"], calls.append, "user:ann")
    Approvals(store).reject(a["id"], "user:ann", "not now")
    with pytest.raises(NotApproved):
        Approvals(store).execute_write(a["id"], calls.append, "user:ann")
    with pytest.raises(NotApproved):
        Approvals(store).execute_write("missing", calls.append, "user:ann")
    assert calls == [], "the writer was never called"
    events = [e["event"] for e in store.audit_log(a["created_at"][:7])]
    assert events.count("action.write_refused") == 3


def test_approved_action_executes_once(store):
    a = propose(store)
    ok = Approvals(store).approve(a["id"], "user:ann")
    assert ok["decided_by"] == "user:ann" and ok["status"] == "approved"
    done = Approvals(store).execute_write(a["id"], lambda x: {"task_id": "t9"}, "system")
    assert done["status"] == "executed" and done["result"] == {"task_id": "t9"}
    with pytest.raises(NotApproved):
        Approvals(store).execute_write(a["id"], lambda x: {}, "system")
    assert [h["event"] for h in done["history"]] == ["proposed", "approved", "executed"]


def test_a_decision_is_final(store):
    a = propose(store)
    Approvals(store).approve(a["id"], "user:ann")
    with pytest.raises(ActionError):
        Approvals(store).reject(a["id"], "user:bob")


def test_edit_changes_wording_only_and_is_recorded(store):
    a = propose(store)
    e = Approvals(store).edit(a["id"], "user:ann", {"preview": "Email Acme instead."})
    assert e["preview"] == "Email Acme instead." and e["edited_by"] == "user:ann"
    assert e["status"] == "pending"
    with pytest.raises(ActionError):
        Approvals(store).edit(a["id"], "user:ann", {"kind": "draft_email"})


def test_writer_failure_marks_the_action_failed(store):
    a = propose(store)
    Approvals(store).approve(a["id"], "user:ann")

    def boom(_):
        raise ConnectionError("crm down")

    with pytest.raises(ConnectionError):
        Approvals(store).execute_write(a["id"], boom, "system")
    assert Approvals(store).get(a["id"])["status"] == "failed"


def test_auto_approval_only_for_low_risk_kinds(store):
    a = propose(store, auto_approve=True)
    assert a["status"] == "approved" and a["decided_by"] == "agent:pipeline_hygiene"
    risky = P.model_copy(
        update={"kind": "draft_email", "target": P.target.model_copy(update={"id": "d2"})}
    )
    b = propose(store, risky, auto_approve=True)
    assert b["status"] == "pending"


def test_one_open_proposal_per_record(store):
    a, b = propose(store), propose(store)
    assert a["id"] == b["id"] and len(Approvals(store).queue()) == 1
