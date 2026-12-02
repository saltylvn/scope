"""Map each CRM's raw records onto the common model (build plan 1.4, design 6.1).

Rules every mapper follows, so nothing downstream needs to know the source CRM:

- Ids are strings. Owner, company, contact, deal, and activity ids are the CRM's own ids.
- A closed deal's `stage` is `closed_won` or `closed_lost`, and its stage history ends with an
  entry for that stage at `closed_at`. Open deals keep the CRM's stage name.
- Meetings count as outbound; notes and tasks are internal.
- Contact emails are stored only as `hash_email(...)`.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from scope_common.model import Row

from . import hubspot, pipedrive
from .rules import CLOSED_LOST, CLOSED_WON

Tables = dict[str, list[Row]]
MAPPERS: dict[str, Callable[[dict[str, list[dict]], str, datetime], Tables]] = {
    "hubspot": hubspot.map_objects,
    "pipedrive": pipedrive.map_objects,
}

__all__ = ["CLOSED_LOST", "CLOSED_WON", "MAPPERS", "map_company", "read_raw"]


def read_raw(raw_source_dir: Path) -> dict[str, list[dict]]:
    """Read the newest `dt=` partition of every object under `raw/<source>/`."""
    out: dict[str, list[dict]] = {}
    for obj_dir in sorted(p for p in Path(raw_source_dir).iterdir() if p.is_dir()):
        partitions = sorted(obj_dir.glob("dt=*"))
        if not partitions:
            continue
        rows: list[dict] = []
        for part in sorted(partitions[-1].glob("*.json.gz")):
            text = gzip.decompress(part.read_bytes()).decode()
            rows.extend(json.loads(line) for line in text.splitlines() if line)
        out[obj_dir.name] = rows
    return out


def map_company(company_dir: Path, synced_at: datetime) -> Tables:
    """Map one seeded or synced company directory (`<org>/raw/<source>/...`) to common tables."""
    company_dir = Path(company_dir)
    (source_dir,) = [p for p in (company_dir / "raw").iterdir() if p.is_dir()]
    source = source_dir.name
    if source not in MAPPERS:
        raise ValueError(f"no mapper for source {source!r}")
    return MAPPERS[source](read_raw(source_dir), company_dir.name, synced_at)
