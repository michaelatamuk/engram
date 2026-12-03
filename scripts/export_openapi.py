"""Write web/openapi.json from the FastAPI application."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from engram.config import load  # noqa: E402
from engram.interfaces.web.asgi import create_app  # noqa: E402

target = ROOT / "web" / "openapi.json"
target.write_text(
    json.dumps(create_app(load(home=ROOT)).openapi(), indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)
print(f"wrote {target.relative_to(ROOT)}")
