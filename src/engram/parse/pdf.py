"""PDF text extraction. Requires the optional ``pymupdf`` dependency."""

from __future__ import annotations

import sys
from pathlib import Path


def read(path: Path) -> str:
    try:
        import fitz
    except ImportError:
        print(f"skip {path.name}: pip install pymupdf", file=sys.stderr)
        return ""

    with fitz.open(path) as document:
        return "\n\n".join(page.get_text() for page in document)
