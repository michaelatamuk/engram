"""Readable text from HTML. Requires the optional ``trafilatura`` dependency."""

from __future__ import annotations

from pathlib import Path

from ...log import get

log = get("parse.html")


def read(path: Path) -> str:
    try:
        import trafilatura
    except ImportError:
        log.warning("skipping %s: install engram[parsers] for HTML", path.name)
        return ""

    raw = path.read_text(encoding="utf-8", errors="replace")
    return trafilatura.extract(raw) or ""
