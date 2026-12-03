"""Shared constants and helpers for the CRM mappers."""

from __future__ import annotations

from datetime import UTC, datetime

from scope_common.model import DealStageHistory

CLOSED_WON = "closed_won"
CLOSED_LOST = "closed_lost"


def history_rows(
    entries: list[tuple[str, datetime]], *, deal_id: str, lineage: dict
) -> list[DealStageHistory]:
    """Turn (stage, entered_at) pairs into rows; each stage is exited when the next is entered."""
    entries = sorted(entries, key=lambda e: e[1])
    rows = []
    for i, (stage, entered) in enumerate(entries):
        exited = entries[i + 1][1] if i + 1 < len(entries) else None
        rows.append(
            DealStageHistory(
                **{**lineage, "source_id": f"{deal_id}:{i}"},
                deal_id=deal_id,
                stage=stage,
                entered_at=entered,
                exited_at=exited,
            )
        )
    return rows


def utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
