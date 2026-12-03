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
_LINK = re.compile(r"\[\[([^\]|#]+)(#[^\]|]+)?(?:\|([^\]]+))?\]\]")
_TAG = re.compile(r"(?<![\w#])#([A-Za-z0-9][A-Za-z0-9/_-]*)")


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


def _rewrite_links(
    text: str, links: dict[str, str], unresolved: set[str]
) -> str:
    def replace(match: re.Match[str]) -> str:
        title = match.group(1).strip()
        anchor = match.group(2) or ""
        alias = match.group(3)
        path = links.get(title.lower())
        if not path:
            unresolved.add(title)
            return match.group(0)
        label = (alias or title).strip()
        return f"[[{path}{anchor}|{label}]]"

    return _LINK.sub(replace, text)


def _render(
    blocks: list[dict],
    links: dict[str, str],
    unresolved: set[str],
    depth: int = 0,
) -> list[str]:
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
            text = _rewrite_links(text, links, unresolved)
            marker = "- [x] " if done else "- [ ] " if todo else "- "
            lines.append("  " * depth + marker + text)
            lines.extend(_render(_children(block), links, unresolved, depth + 1))
        else:
            lines.extend(_render(_children(block), links, unresolved, depth))
    return lines


def _tags(blocks: list[dict]) -> set[str]:
    found: set[str] = set()
    for block in blocks:
        found.update(_TAG.findall(_string(block)))
        found.update(_tags(_children(block)))
    return found


def _frontmatter(title: str, uid: str, tags: set[str]) -> str:
    meta = {
        "title": title,
        "source": "roam",
        "tags": ["roam", *sorted(tags)],
    }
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
    unresolved_refs = 0
    unresolved_links: set[str] = set()
    links = {
        _title(page).lower(): f"{folder}/{_slug(_title(page), _uid(page))}"
        for page in pages
    }

    for page in pages:
        title = _title(page)
        uid = _uid(page)
        lines = _render(_children(page), links, unresolved_links)
        body = "\n".join(lines) or "_No blocks._"
        unresolved_refs += len(_BLOCK_REF.findall(body))
        tags = _tags(_children(page))
        text = f"---\n{_frontmatter(title, uid, tags)}\n---\n# {title}\n\n{body}\n"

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
        "unresolved_refs": unresolved_refs,
        "unresolved_links": len(unresolved_links),
    }
