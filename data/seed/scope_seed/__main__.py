"""Usage: python -m scope_seed [--seed 42] [--today YYYY-MM-DD] [--out dist/seed]"""

import argparse
from datetime import date
from pathlib import Path

from . import generate

parser = argparse.ArgumentParser(description="Generate Scope's seeded demo CRM data.")
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--today", type=date.fromisoformat, default=date.today())
parser.add_argument("--out", type=Path, default=Path("dist/seed"))
args = parser.parse_args()
for company in generate(args.seed, args.today, args.out):
    print(f"{company['org_id']:24} {company['source_system']:10} {company['company_name']}")
