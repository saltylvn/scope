"""Shared facts and helpers for the MCP server tests (imported by the tests and conftest.py)."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Awaitable, Callable
from datetime import date
from pathlib import Path
from typing import Any

TODAY = date(2026, 12, 2)
ORGS = ("lumen-lark-creative", "ridgeline-managed-it", "cedar-pine-home")


def tree_digest(root: Path) -> dict[str, str]:
    """Every file under the demo folder and its hash: a tool that wrote anything changes it."""
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def run(coro_fn: Callable[[], Awaitable[Any]]) -> Any:
    return asyncio.run(coro_fn())
