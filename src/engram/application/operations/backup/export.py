"""Export one note, the digest, or the whole vault as bytes."""

from __future__ import annotations

import html as html_lib
import re
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt

from ....config import Settings
from ....core.errors import EngramError
from ....parse import frontmatter
from ....store import sqlite
from ...content.notes.paths import resolve_note
from ...knowledge.digest.build import digest as build_digest
from ...knowledge.digest.render import render_digest
from .archive import backup

_WIKILINK = re.compile(
    r"(!?)\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]"
)
_MARKDOWN = MarkdownIt(
    "commonmark", {"html": False, "linkify": False}
).enable(["table", "strikethrough"])
_STYLE = """
body{max-width:760px;margin:2rem auto;padding:0 1rem;
font:16px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1a1a1a}
h1,h2,h3{line-height:1.25}code{background:#f0eee8;padding:1px 4px;border-radius:4px;
font:13px ui-monospace,Consolas,monospace}pre{background:#f0eee8;padding:12px;
border-radius:8px;overflow:auto}blockquote{border-left:3px solid #e0a33e;
margin:1rem 0;padding-left:1rem;color:#6f6a60}
table{border-collapse:collapse}th,td{border:1px solid #ddd;padding:6px 8px}
a{color:#8a5a12}
""".strip()


def _wikilinks(
    text: str, href_for: Callable[[str], str | None] | None = None
) -> str:
    def replace(match: re.Match[str]) -> str:
        target = match.group(2).strip()
        if not target:
            return match.group(0)
        path = target.replace("\\", "/")
        if not path.lower().endswith(".md"):
            path += ".md"
        label = (match.group(4) or target).strip().replace("]", "\\]")
        if href_for is not None:
            href = href_for(path)
            if href is None:
                return label
        else:
            href = quote(path, safe="/")
        anchor = (match.group(3) or "").strip()
        if anchor:
            href += "#" + quote(anchor, safe="")
        return f"[{label}]({href})"

    return _WIKILINK.sub(replace, text)


def render_body(
    body: str, href_for: Callable[[str], str | None] | None = None
) -> str:
    return _MARKDOWN.render(_wikilinks(body, href_for))


def render_page(title: str, body_html: str) -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title>"
        f"<style>{_STYLE}</style></head><body>"
        f"<h1>{html_lib.escape(title)}</h1>"
        + body_html
        + "</body></html>"
    )


def _render_body(body: str) -> str:
    return render_body(body)


def export_note(cfg: Settings, rel: str, as_html: bool = False) -> dict:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    text = target.read_text(encoding="utf-8", errors="replace")
    if not as_html:
        return {"text": text, "filename": Path(rel).name, "media": "text/markdown"}
    meta, body = frontmatter.split(text)
    title = str(meta.get("title") or Path(rel).stem)
    html = render_page(title, _render_body(body))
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
