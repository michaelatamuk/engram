"""Write web/openapi.json from the Pydantic models."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from engram.interfaces.web.openapi import document  # noqa: E402

target = ROOT / "web" / "openapi.json"
target.write_text(
    json.dumps(document(), indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)
print(f"wrote {target.relative_to(ROOT)}")
