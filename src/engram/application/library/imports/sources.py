"""Dispatch a single-file source import."""

from __future__ import annotations

from pathlib import Path

from ....config import Settings
from .email_sources import import_email, import_mbox
from .epub import import_epub
from .text_sources import (
    import_bookmarks,
    import_chat,
    import_code,
    import_csv,
    import_history,
    import_image,
    import_opml,
    import_rss,
)
from .transcripts import import_transcript


def import_source(cfg: Settings, kind: str, path: Path) -> dict:
    """Import one EPUB, transcript, table, code, links or chat file."""
    handlers = {
        "epub": import_epub,
        "transcript": import_transcript,
        "csv": import_csv,
        "code": import_code,
        "bookmarks": import_bookmarks,
        "feeds": import_opml,
        "rss": import_rss,
        "chat": import_chat,
        "image": import_image,
        "email": import_email,
        "mbox": import_mbox,
        "history": import_history,
    }
    handler = handlers.get(kind)
    if handler is None:
        raise RuntimeError(f"unknown source kind: {kind}")
    return handler(cfg, path)
