"""Export one note, the digest, or the whole vault as bytes."""

from __future__ import annotations

import html as html_lib
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from ....config import Settings
from ....core.errors import EngramError
from ....parse import frontmatter
from ....store import sqlite
from ...content.notes.paths import resolve_note
from ...knowledge.digest.build import digest as build_digest
from ...knowledge.digest.render import render_digest
from .archive import backup


def export_note(cfg: Settings, rel: str, as_html: bool = False) -> dict:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    text = target.read_text(encoding="utf-8", errors="replace")
    if not as_html:
        return {"text": text, "filename": Path(rel).name, "media": "text/markdown"}
    meta, body = frontmatter.split(text)
    title = str(meta.get("title") or Path(rel).stem)
    paragraphs = [
        f"<p>{html_lib.escape(part.strip()).replace(chr(10), '<br>')}</p>"
        for part in re.split(r"\n\s*\n", body)
        if part.strip()
    ]
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title></head><body>"
        f"<h1>{html_lib.escape(title)}</h1>"
        + "".join(paragraphs)
        + "</body></html>"
    )
    return {
        "text": html,
        "filename": Path(rel).with_suffix(".html").name,
        "media": "text/html",
    }


def export_digest(cfg: Settings) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        data = build_digest(conn, cfg)
    finally:
        conn.close()
    text = render_digest(data)
    return {
        "text": text,
        "filename": f"engram-digest-{data['date']}.md",
        "media": "text/markdown",
    }


def export_vault_bytes(cfg: Settings) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "vault.zip"
        backup(cfg, target)
        return {
            "data": target.read_bytes(),
            "filename": f"engram-vault-{datetime.now(UTC).date().isoformat()}.zip",
            "media": "application/zip",
        }
