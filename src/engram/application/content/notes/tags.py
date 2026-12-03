"""Tag listing and front-matter tag edits."""

from __future__ import annotations

import yaml

from ....config import Settings
from ....core.errors import EngramError
from ....parse import frontmatter
from .paths import resolve_note
from .write import write_note


def tags(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT tag, COUNT(*) AS total FROM tags "
        "GROUP BY tag ORDER BY total DESC, tag ASC"
    ).fetchall()
    return [{"tag": row["tag"], "count": row["total"]} for row in rows]


def set_tags(cfg: Settings, rel: str, new_tags: list[str]) -> dict:
    """Rewrite the note's front matter tags through the write path."""
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    meta["tags"] = sorted({tag.strip().lower() for tag in new_tags if tag.strip()})

    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    content = f"---\n{front}\n---\n{body}"
    return write_note(cfg, rel, content)
