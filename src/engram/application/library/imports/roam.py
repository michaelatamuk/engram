"""Turn a Roam JSON export into markdown notes."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from ....config import Settings
from ....core.errors import EngramError
from ....store import sqlite
from ...content.indexing.ingest import ingest
from ...content.notes.paths import resolve_note

_BLOCK_REF = re.compile(r"\(\(([A-Za-z0-9_-]+)\)\)")


def _pages(data: object) -> list[dict]:
    if isinstance(data, list):
        return [page for page in data if isinstance(page, dict)]
    if isinstance(data, dict) and isinstance(data.get("pages"), list):
        return [page for page in data["pages"] if isinstance(page, dict)]
    raise EngramError("expected a Roam JSON export: a page list or {pages: [...]}")


def _title(page: dict) -> str:
    value = page.get("title") or page.get(":node/title") or "Untitled"
    return str(value).replace("\n", " ").strip() or "Untitled"


def _uid(page: dict) -> str:
    return str(page.get("uid") or page.get(":block/uid") or "").strip()


def _children(block: dict) -> list[dict]:
    value = block.get("children") or block.get(":block/children") or []
    return [item for item in value if isinstance(item, dict)]


def _string(block: dict) -> str:
    return str(block.get("string") or block.get(":block/string") or "").strip()


def _slug(title: str, uid: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:80]
    return value or f"roam-{uid or 'page'}"


def _render(blocks: list[dict], depth: int = 0) -> list[str]:
    lines: list[str] = []
    for block in blocks:
        text = _string(block)
        done = "{{[[DONE]]}}" in text
        todo = "{{[[TODO]]}}" in text
        text = (
            text.replace("{{[[TODO]]}}", "")
            .replace("{{[[DONE]]}}", "")
            .strip()
        )
        if text.startswith("{{[[query]]") or text.startswith("{{[[embed]]"):
            text = ""
        if text:
            marker = "- [x] " if done else "- [ ] " if todo else "- "
            lines.append("  " * depth + marker + text)
            lines.extend(_render(_children(block), depth + 1))
        else:
            lines.extend(_render(_children(block), depth))
    return lines


def _frontmatter(title: str, uid: str) -> str:
    meta = {"title": title, "source": "roam", "tags": ["roam"]}
    if uid:
        meta["roam_uid"] = uid
    return yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()


def import_roam(
    cfg: Settings, path: Path, target: str = "inbox/roam"
) -> dict[str, int]:
    """Write each Roam page as a nested markdown list and index once."""
    folder = target.strip().strip("/")
    if not folder or ".." in Path(folder).parts:
        raise EngramError("target must stay inside the vault")

    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EngramError(f"cannot read Roam JSON: {exc}") from exc

    pages = _pages(data)
    imported = 0
    skipped = 0
    unresolved = 0

    for page in pages:
        title = _title(page)
        uid = _uid(page)
        lines = _render(_children(page))
        body = "\n".join(lines) or "_No blocks._"
        unresolved += len(_BLOCK_REF.findall(body))
        text = f"---\n{_frontmatter(title, uid)}\n---\n# {title}\n\n{body}\n"

        rel = f"{folder}/{_slug(title, uid)}.md"
        destination = resolve_note(cfg, rel)
        if destination.is_file():
            existing = destination.read_text(encoding="utf-8", errors="replace")
            if not uid or f"roam_uid: {uid}" in existing:
                skipped += 1
                continue
            rel = f"{folder}/{_slug(title, uid)}-{uid[:8]}.md"
            destination = resolve_note(cfg, rel)
            if destination.is_file():
                skipped += 1
                continue

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        imported += 1

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()

    return {
        "pages": len(pages),
        "imported": imported,
        "skipped": skipped,
        "unresolved_refs": unresolved,
    }
