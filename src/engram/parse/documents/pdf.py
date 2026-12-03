"""PDF text extraction. Requires the optional ``pymupdf`` dependency."""

from __future__ import annotations

from pathlib import Path

from ...log import get

log = get("parse.pdf")


def read(path: Path) -> str:
    try:
        import fitz
    except ImportError:
        log.warning("skipping %s: install engram[parsers] for PDF", path.name)
        return ""

    with fitz.open(path) as document:
        return "\n\n".join(page.get_text() for page in document)
