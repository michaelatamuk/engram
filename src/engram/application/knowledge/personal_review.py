"""Reviewing personal facts: confirmation, decay, duplicates and merges."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from difflib import SequenceMatcher

import yaml

from ...config import Settings
from ...core.errors import EngramError
from ...core.text.slug import slugify
from ...parse import frontmatter
from ..content.notes.paths import resolve_note
from ..content.notes.write import write_note
from .personal import (
    MEMORY_DIR,
    STALE_DAYS,
    _active,
    _memory_note,
    _memory_rel,
    forget_fact,
)


def confirm_fact(cfg: Settings, key: str) -> dict:
    """Mark a fact as reviewed today, increasing its strength."""
    rel = _memory_rel(key)
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"nothing remembered under {key!r}")
    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    meta["confirmed"] = datetime.now(UTC).date().isoformat()
    meta["confirmations"] = int(meta.get("confirmations") or 0) + 1
    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    write_note(cfg, rel, f"---\n{front}\n---\n{body.strip()}\n")
    note = _memory_note(cfg, rel)
    assert note is not None
    return note


def stale_facts(
    cfg: Settings, days: int = STALE_DAYS, limit: int = 50
) -> list[dict]:
    """Facts that have not been confirmed for a while, oldest first."""
    root = cfg.vault / MEMORY_DIR
    if not root.is_dir():
        return []
    stale: list[dict] = []
    for path in root.glob("*.md"):
        note = _memory_note(cfg, path.relative_to(cfg.vault).as_posix())
        if not note or not _active(note):
            continue
        try:
            age = (
                datetime.now(UTC).date()
                - date.fromisoformat(note["confirmed"])
            ).days
        except ValueError:
            age = STALE_DAYS
        if age >= days:
            stale.append(note)
    stale.sort(key=lambda item: (item["confirmed"], item["key"]))
    return stale[: max(1, limit)]


def _normal(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()


def duplicate_facts(
    cfg: Settings, threshold: float = 0.8, limit: int = 20
) -> list[dict]:
    """Pairs of active facts in the same scope with similar text."""
    root = cfg.vault / MEMORY_DIR
    if not root.is_dir():
        return []
    notes = []
    for path in sorted(root.glob("*.md")):
        note = _memory_note(cfg, path.relative_to(cfg.vault).as_posix())
        if note and _active(note):
            notes.append(note)
    pairs: list[dict] = []
    for index, left in enumerate(notes):
        for right in notes[index + 1 :]:
            if left["scope"] != right["scope"]:
                continue
            score = SequenceMatcher(
                None, _normal(left["text"]), _normal(right["text"])
            ).ratio()
            if score >= threshold:
                pairs.append(
                    {"keep": left, "drop": right, "score": round(score, 3)}
                )
    pairs.sort(key=lambda item: item["score"], reverse=True)
    return pairs[: max(1, limit)]


def merge_facts(cfg: Settings, keep: str, drop: str) -> dict:
    """Keep one fact and forget a duplicate, with a durable reason."""
    if slugify(keep, limit=60) == slugify(drop, limit=60):
        raise EngramError("cannot merge a fact with itself")
    kept = _memory_rel(keep)
    if not resolve_note(cfg, kept).is_file():
        raise EngramError(f"nothing remembered under {keep!r}")
    if not resolve_note(cfg, _memory_rel(drop)).is_file():
        raise EngramError(f"nothing remembered under {drop!r}")
    forget_fact(cfg, drop, reason=f"merged into {keep}")
    return {"kept": keep, "dropped": drop, "path": kept}
