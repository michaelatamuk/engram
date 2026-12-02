"""Readable text from HTML. Requires the optional ``trafilatura`` dependency."""

from __future__ import annotations

import sys
from pathlib import Path


def read(path: Path) -> str:
    try:
        import trafilatura
    except ImportError:
        print(f"skip {path.name}: pip install trafilatura", file=sys.stderr)
        return ""

    raw = path.read_text(encoding="utf-8", errors="replace")
    return trafilatura.extract(raw) or ""
