import gzip
import json
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from scope_seed import generate

TODAY = date(2026, 12, 2)
SEED = int(os.environ.get("SCOPE_TEST_SEED", "42"))


@pytest.fixture(scope="session")
def seeded(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("seed")
    generate(seed=SEED, today=TODAY, out=out)
    return out


def read(company_dir: Path, source: str, obj: str) -> list[dict]:
    files = sorted((company_dir / "raw" / source / obj).glob("dt=*/*.json.gz"))
    assert files, f"no files for {source}/{obj}"
    rows = []
    for f in files:
        rows += [json.loads(line) for line in gzip.decompress(f.read_bytes()).splitlines()]
    return rows


def truth(company_dir: Path) -> dict:
    return json.loads((company_dir / "truth.json").read_text())


def now_utc() -> datetime:
    return datetime.combine(TODAY, datetime.min.time(), tzinfo=UTC) + timedelta(days=1)
