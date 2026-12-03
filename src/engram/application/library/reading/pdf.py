"""PDF resolution and page text for the reader."""

from __future__ import annotations

from pathlib import Path

from ....config import Settings
from ....core.errors import EngramError
from ...content.notes.paths import resolve_note


def pdf_file(cfg: Settings, rel: str) -> Path:
    """Resolve a PDF inside the vault; everything else is refused."""
    if Path(rel).suffix.lower() != ".pdf":
        raise EngramError("only PDFs can be read here")
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    return target


def pdf_pages(cfg: Settings, rel: str) -> dict:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    try:
        import fitz
    except ImportError:
        raise EngramError(
            "PDF reading needs pymupdf; install engram[parsers]"
        ) from None

    pages: list[dict] = []
    with fitz.open(target) as document:
        for index, page in enumerate(document, start=1):
            pages.append({"page": index, "text": page.get_text()})
    return {"path": rel, "pages": pages}
