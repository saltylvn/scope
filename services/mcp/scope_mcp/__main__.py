"""Run the MCP server on this machine over the demo build (`make mcp-local`).

    python -m scope_mcp --demo dist/demo --port 8000

Listens on 127.0.0.1 only; the endpoint is http://127.0.0.1:<port>/mcp.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from .server import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path, default=Path("dist/demo"))
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not (args.demo / "companies.json").is_file():
        parser.error(f"{args.demo} has no demo build; run `make demo-data` first")
    print(f"Scope MCP server on http://127.0.0.1:{args.port}/mcp (Ctrl-C to stop)")
    uvicorn.run(create_app(args.demo), host="127.0.0.1", port=args.port, log_level="info")


if __name__ == "__main__":
    main()
