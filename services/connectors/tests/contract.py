"""The contract every CrmConnector must pass (design section 7, build plan 1.3).

A connector's test module subclasses `ConnectorContract` and provides a `connector` fixture.
The fixture connector runs it now; HubSpot and Pipedrive run it against recorded responses
in Phase 9.
"""

from datetime import UTC, datetime, timedelta

import pytest

from scope_connectors import (
    AccessReport,
    ApprovedAction,
    CrmConnector,
    NotApproved,
    Page,
    ProposedAction,
)


def pull_all(connector, obj, cursor=None, limit=50):
    records, pages = [], 0
    while True:
        page = connector.pull(obj, cursor, limit=limit)
        assert isinstance(page, Page)
        assert len(page.records) <= limit
        records += page.records
        cursor = page.next_cursor
        pages += 1
        if not page.has_more:
            return records, cursor, pages
        assert pages < 10_000, "pagination never ended"


def a_task(connector) -> ProposedAction:
    return ProposedAction(
        id="act-1",
        type="create_task",
        target_object=connector.deal_object,
        target_id=connector.any_id(connector.deal_object),
        changes={"subject": "Follow up on proposal", "due_date": "2026-12-09"},
        reason="Deal has had no activity for 41 days",
        proposed_by="agent:pipeline-hygiene",
    )


def approve(action, by="owner@example.com") -> ApprovedAction:
    return ApprovedAction.approve(action, approved_by=by, approved_at=datetime.now(UTC))


class ConnectorContract:
    # ---------- shape ----------

    def test_is_a_crm_connector(self, connector):
        assert isinstance(connector, CrmConnector)
        assert connector.source_system in {"hubspot", "pipedrive"}

    def test_check_access_reports_every_object(self, connector):
        report = connector.check_access()
        assert isinstance(report, AccessReport)
        assert report.source_system == connector.source_system
        assert set(report.objects) == set(connector.objects)
        assert all(a.read for a in report.objects.values())
        assert report.missing == []

    # ---------- read path ----------

    def test_pull_pages_through_every_record_once(self, connector):
        for obj in connector.objects:
            records, _, pages = pull_all(connector, obj, limit=37)
            ids = [connector.record_id(obj, r) for r in records]
            assert len(ids) == len(set(ids)), f"duplicates in {obj}"
            assert len(ids) == connector.count(obj), obj
            assert pages >= 1

    def test_pull_resumes_from_a_cursor(self, connector):
        obj = connector.activity_object
        everything, _, _ = pull_all(connector, obj, limit=100)
        first = connector.pull(obj, None, limit=100)
        assert first.has_more
        rest, _, _ = pull_all(connector, obj, cursor=first.next_cursor, limit=100)
        assert first.records + rest == everything

    def test_final_cursor_returns_nothing_new(self, connector):
        for obj in connector.objects:
            _, cursor, _ = pull_all(connector, obj)
            page = connector.pull(obj, cursor)
            assert page.records == [] and not page.has_more, obj
            assert page.next_cursor == cursor, "an empty pull must not move the cursor"

    def test_unknown_object_is_rejected(self, connector):
        with pytest.raises(KeyError):
            connector.pull("invoices", None)

    def test_bad_cursor_is_rejected(self, connector):
        with pytest.raises(ValueError):
            connector.pull(connector.deal_object, "not-a-cursor")

    # ---------- write path: nothing changes without a recorded approval ----------

    def test_propose_write_previews_without_changing_anything(self, connector):
        before = connector.count(connector.deal_object)
        preview = connector.propose_write(a_task(connector))
        assert preview.action_id == "act-1"
        assert preview.summary
        assert connector.writes == []
        assert connector.count(connector.deal_object) == before

    def test_execute_write_rejects_an_unapproved_action(self, connector):
        with pytest.raises(NotApproved):
            connector.execute_write(a_task(connector))
        assert connector.writes == []

    def test_execute_write_rejects_an_action_edited_after_approval(self, connector):
        approved = approve(a_task(connector))
        tampered = approved.model_copy(
            update={"action": approved.action.model_copy(update={"changes": {"subject": "x"}})}
        )
        with pytest.raises(NotApproved):
            connector.execute_write(tampered)
        assert connector.writes == []

    def test_execute_write_rejects_a_rejected_decision(self, connector):
        rejected = approve(a_task(connector)).model_copy(update={"decision": "rejected"})
        with pytest.raises(NotApproved):
            connector.execute_write(rejected)

    def test_execute_write_applies_an_approved_action_once(self, connector):
        approved = approve(a_task(connector))
        result = connector.execute_write(approved)
        assert result.ok and result.action_id == "act-1"
        assert result.approved_by == "owner@example.com"
        with pytest.raises(NotApproved):
            connector.execute_write(approved)  # replaying an approval is refused
        assert len(connector.writes) == 1

    def test_approval_must_name_a_person_and_a_time(self, connector):
        with pytest.raises(ValueError):
            ApprovedAction.approve(a_task(connector), approved_by="", approved_at=datetime.now(UTC))
        with pytest.raises(ValueError):
            ApprovedAction.approve(
                a_task(connector),
                approved_by="a@b.example",
                approved_at=datetime.now(UTC) + timedelta(days=1),
            )
