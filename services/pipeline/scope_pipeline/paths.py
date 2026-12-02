"""Where the SQL and the metric catalogue live: the repository's `data/` folder, or the copy
packed beside the code in a Lambda bundle (SCOPE_DATA_DIR)."""

from __future__ import annotations

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("SCOPE_DATA_DIR") or Path(__file__).resolve().parents[3] / "data")
