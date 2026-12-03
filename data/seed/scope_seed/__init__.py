"""Deterministic seed generator for Scope's three demo companies (build plan 1.2)."""

from __future__ import annotations

import gzip
import json
from datetime import date
from pathlib import Path

from . import render_hubspot, render_pipedrive
from .profiles import PROFILES
from .world import build_world

RENDERERS = {"hubspot": render_hubspot.render, "pipedrive": render_pipedrive.render}


def _write_jsonl_gz(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows)
    path.write_bytes(gzip.compress(body.encode(), mtime=0))


def generate(seed: int, today: date, out: Path) -> list[dict]:
    """Write raw CRM files and ground truth for every demo company. Returns the manifest."""
    out = Path(out)
    manifest = []
    for profile in PROFILES:
        world = build_world(profile, seed, today)
        objects, planted = RENDERERS[profile.source](world)
        root = out / profile.org_id
        for obj, rows in objects.items():
            _write_jsonl_gz(
                root
                / "raw"
                / profile.source
                / obj
                / f"dt={today.isoformat()}"
                / "part-00000.json.gz",
                rows,
            )
        truth = {
            "org_id": profile.org_id,
            "company_name": profile.name,
            "source_system": profile.source,
            "time_zone": profile.tz,
            "seed": seed,
            "today": today.isoformat(),
            "counts": {obj: len(rows) for obj, rows in sorted(objects.items())},
            "planted": planted,
        }
        (root / "truth.json").write_text(json.dumps(truth, indent=2, sort_keys=True) + "\n")
        manifest.append(
            {k: truth[k] for k in ("org_id", "company_name", "source_system", "time_zone")}
        )
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
