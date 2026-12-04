"""Build the Lambda bundles (build plan 3.3).

    uv run python infra/scripts/build_lambdas.py            # arm64 bundles for deploy
    uv run python infra/scripts/build_lambdas.py --smoke    # host-arch bundles, then run them

Writes dist/lambda/pipeline, api, agents and slack: our packages, the SQL and
metric catalogue, and their third-party wheels, pinned to the versions in uv.lock. Lambda's
Python runtime already has boto3, so it is not packed.

The pipeline bundle is large (DuckDB and pyarrow) and must stay under Lambda's 250 MB unzipped
limit, so the parts of pyarrow Scope never loads are removed (Flight, Substrait, C++ headers,
Cython sources). The smoke run proves the trimmed bundle still builds the demo marts with no
other packages on the path.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dist" / "lambda"
LIMIT_BYTES = 250 * 1024 * 1024
HEADROOM_BYTES = 20 * 1024 * 1024

BUNDLES = {
    "pipeline": {
        "wheels": ["duckdb", "pyarrow", "pydantic", "pyyaml", "tzdata"],
        "packages": [
            "services/common/scope_common",
            "services/connectors/scope_connectors",
            "services/pipeline/scope_pipeline",
            "data/seed/scope_seed",
        ],
        "data": True,
    },
    "api": {
        "wheels": ["pyjwt", "cryptography", "pydantic", "pyyaml", "tzdata"],
        # The API reads agent definitions and the approval path, never Strands or a model.
        "packages": [
            "services/common/scope_common",
            "services/api/scope_api",
            "services/agents/scope_agents",
        ],
        "data": False,
        "extra": ["services/agents/definitions"],
    },
    # Agents read the marts with DuckDB and the catalogue from metrics.yaml; no pyarrow.
    "agents": {
        "wheels": ["duckdb", "pydantic", "pyyaml", "tzdata", "strands-agents"],
        "packages": [
            "services/common/scope_common",
            "services/pipeline/scope_pipeline",
            "services/agents/scope_agents",
            "services/slack/scope_slack",
        ],
        "data": True,
        "extra": ["services/agents/definitions"],
    },
    # The Slack receiver must answer inside 3 seconds: our code only, no wheels (boto3 is in the
    # runtime), so it starts fast. The Slack worker runs from the agents bundle.
    "slack": {
        "wheels": [],
        "packages": ["services/slack/scope_slack"],
        "data": False,
    },
}

TRIM = [
    "pyarrow/include",
    "pyarrow/src",
    "pyarrow/tests",
    "pyarrow/libarrow_flight.so*",
    "pyarrow/_flight*.so",
    "pyarrow/libarrow_python_flight.so*",
    "pyarrow/*.pyx",
    "pyarrow/*.pxd",
    "pyarrow/*.pxi",
    "**/__pycache__",
]


def pinned(names: list[str]) -> list[str]:
    """`name==version` for each wheel and its dependencies, from uv.lock."""
    text = subprocess.run(
        ["uv", "export", "--no-dev", "--no-hashes", "--format", "requirements-txt"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    lock = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "==" in line:
            spec = line.split(";")[0].strip()
            lock[spec.split("==")[0].lower()] = spec
    missing = [n for n in names if n not in lock]
    if missing:
        raise SystemExit(f"not in uv.lock: {missing}")
    return [lock[n] for n in names]


def size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def build(name: str, target: Path, python_platform: str) -> int:
    spec = BUNDLES[name]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    subprocess.run(
        [
            "uv", "pip", "install", "--quiet", "--target", str(target),
            "--python-platform", python_platform, "--python-version", "3.13",
            "--only-binary=:all:", *pinned(spec["wheels"]),
        ],
        cwd=ROOT,
        check=True,
    ) if spec["wheels"] else None  # fmt: skip
    for pkg in spec["packages"]:
        shutil.copytree(ROOT / pkg, target / Path(pkg).name, ignore=shutil.ignore_patterns("tests"))
    for extra in spec.get("extra", []):
        shutil.copytree(ROOT / extra, target / Path(extra).name)
    if spec["data"]:
        (target / "data").mkdir()
        shutil.copytree(ROOT / "data" / "sql", target / "data" / "sql")
        shutil.copy(ROOT / "data" / "metrics.yaml", target / "data" / "metrics.yaml")
        shutil.copytree(ROOT / "data" / "ask", target / "data" / "ask")  # Ask rules (Phase 6)
    for pattern in TRIM:
        for p in target.glob(pattern):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    total = size(target)
    if total > LIMIT_BYTES - HEADROOM_BYTES:
        raise SystemExit(f"{name} bundle is {total / 2**20:.0f} MB, too close to the 250 MB limit")
    print(f"{name}: {total / 2**20:.0f} MB unzipped")
    return total


SMOKE = """
import os, sys, tempfile
from datetime import date
from pathlib import Path
from scope_pipeline.demo import build_demo
import scope_pipeline.lambdas  # noqa: F401  (imports cleanly without anything else on the path)
out = Path(tempfile.mkdtemp())
build_demo(seed=42, today=date(2026, 12, 2), out=out)
marts = list(out.glob("*/marts/*.arrow"))
assert len(marts) >= 30, marts
print("pipeline bundle built", len(marts), "browser marts")
"""


def smoke() -> None:
    machine = {"x86_64": "x86_64", "AMD64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}
    host = f"{machine[platform.machine()]}-manylinux_2_28"
    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp) / "pipeline"
        build("pipeline", bundle, host)
        # boto3 is supplied by the Lambda runtime; borrow ours for the import check only.
        import boto3
        import botocore

        borrowed = Path(tmp) / "runtime"
        borrowed.mkdir()
        for mod in (boto3, botocore):
            shutil.copytree(Path(mod.__file__).parent, borrowed / mod.__name__)
        for dep in ("jmespath", "dateutil", "s3transfer", "urllib3", "six"):
            m = __import__(dep)
            src = Path(m.__file__)
            dest = borrowed / (src.parent.name if src.name == "__init__.py" else src.name)
            (shutil.copytree if src.name == "__init__.py" else shutil.copy)(
                src.parent if src.name == "__init__.py" else src, dest
            )
        env = {
            "PATH": os.environ["PATH"],
            "PYTHONPATH": f"{bundle}:{borrowed}",
            "SCOPE_DATA_DIR": str(bundle / "data"),
        }
        # -S: no site-packages, so only the bundle (and the runtime's boto3) can be imported.
        subprocess.run([sys.executable, "-S", "-c", SMOKE], env=env, check=True, cwd=tmp)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--platform", default="aarch64-manylinux_2_28")
    args = parser.parse_args()
    if args.smoke:
        smoke()
        return
    for name in BUNDLES:
        build(name, OUT / name, args.platform)


if __name__ == "__main__":
    main()
