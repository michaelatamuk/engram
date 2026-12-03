"""Turn an Evernote export into inbox notes."""

from __future__ import annotations

from pathlib import Path

from ....config import Settings
from ....parse import url as url_reader
from ....parse.documents import evernote as enex_importer
from ....store import sqlite
from ...content.indexing.ingest import ingest
from ...library.captures import add_capture


def import_evernote(cfg: Settings, path: Path) -> dict[str, int]:
    """Turn an .enex export into inbox notes, deduplicating by content."""
    notes = enex_importer.parse(path)
    imported = 0
    duplicates = 0

    for note in notes:
        text = url_reader.plain_text(note["content"]).strip()
        if not text:
            continue
        result = add_capture(
            cfg,
            text,
            source=f"evernote:{path.name}",
            tags=tuple(tag.lower() for tag in note["tags"]),
            title=note["title"],
            index=False,
        )
        if result["duplicate"]:
            duplicates += 1
        else:
            imported += 1

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()

    return {"notes": len(notes), "imported": imported, "duplicates": duplicates}
