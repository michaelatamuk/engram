"""Capture text into the inbox and triage what is waiting there."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from ....config import Settings
from ....core.errors import EngramError
from ....core.text.slug import slugify
from ....parse import frontmatter
from ....store import sqlite
from ....store.sqlite import captures as capture_store
from ...content.indexing.ingest import ingest


def _front_matter(created: str, source: str, tags: tuple[str, ...]) -> str:
    tag_list = ", ".join(json.dumps(tag, ensure_ascii=False) for tag in tags)
    return (
        "---\n"
        f"created: {json.dumps(created)}\n"
        f"source: {json.dumps(source, ensure_ascii=False)}\n"
        f"tags: [{tag_list}]\n"
        "---\n"
    )


def add_capture(
    cfg: Settings,
    text: str,
    source: str = "text",
    tags: tuple[str, ...] = (),
    title: str | None = None,
    index: bool = True,
) -> dict:
    """Write text into inbox/ and index it. Returns path and duplicate flag."""
    body = text.strip()
    if not body:
        raise EngramError("nothing to capture")

    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    created = datetime.now(UTC).astimezone().isoformat(timespec="seconds")

    conn = sqlite.connect(cfg.db_path)
    try:
        existing = capture_store.find_capture(conn, digest)
        if existing is not None and (cfg.vault / existing["path"]).is_file():
            return {"path": existing["path"], "duplicate": True}

        heading = (title or body.splitlines()[0] or "Capture").strip()[:80]
        rel = f"inbox/{created[:10]}-{slugify(heading)}-{digest[:8]}.md"
        target = cfg.vault / rel
        target.parent.mkdir(parents=True, exist_ok=True)

        content = _front_matter(created, source, tags)
        if not body.lstrip().startswith("#"):
            content += f"# {heading}\n\n"
        content += body + "\n"
        target.write_text(content, encoding="utf-8")

        capture_store.save_capture(conn, digest, rel, created)
        conn.commit()
        if index:
            ingest(conn, cfg)
        return {"path": rel, "duplicate": False}
    finally:
        conn.close()


def triage(cfg: Settings) -> list[dict]:
    inbox = cfg.vault / "inbox"
    if not inbox.is_dir():
        return []

    pending: list[dict] = []
    for path in sorted(inbox.glob("*.md")):
        meta, body = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        if frontmatter.tags_of(meta):
            continue
        title = next(
            (line[2:].strip() for line in body.splitlines() if line.startswith("# ")),
            path.stem,
        )
        pending.append(
            {
                "path": str(path.relative_to(cfg.vault)).replace("\\", "/"),
                "title": title,
                "created": str(meta.get("created", "")),
            }
        )
    return pending
