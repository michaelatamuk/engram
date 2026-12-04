"""Curated personal facts stored as markdown memory notes."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

from ...config import Settings
from ...core.errors import EngramError
from ...core.text.slug import slugify
from ...parse import frontmatter
from ...store import sqlite
from ...store.sqlite import tombstones as tombstone_store
from ..clock import now
from ..content.notes.lifecycle import delete_note, history
from ..content.notes.paths import resolve_note
from ..content.notes.write import write_note
from ..retrieval.search import search

MEMORY_DIR = "memory"
MAX_FACT = 4000
_REMIND = re.compile(r"^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SCOPE = re.compile(
    r"^(user|project:[a-z0-9_-]+|session:[a-z0-9_-]+)$"
)


def validate_scope(value: str | None) -> str:
    scope = (value or "").strip() or "user"
    if not _SCOPE.match(scope):
        raise EngramError(
            "scope must be user, project:<id> or session:<id>"
        )
    return scope


def validate_fact(
    text: str, remind: str | None = None, expires: str | None = None
) -> tuple[str, str, str]:
    """Clean and validate a fact, its annual reminder and its expiry."""
    fact = text.strip()
    if not fact:
        raise EngramError("memory text is empty")
    if len(fact) > MAX_FACT:
        raise EngramError(f"memory text is too long (max {MAX_FACT} characters)")
    reminder = (remind or "").strip()
    match = _REMIND.match(reminder) if reminder else None
    if reminder and not match:
        raise EngramError("remind must be MM-DD, for example 07-30")
    if match:
        try:
            datetime(2024, int(match.group(1)), int(match.group(2)))
        except ValueError as exc:
            raise EngramError("remind is not a real date") from exc

    expiry = (expires or "").strip()
    if expiry:
        if not _DATE.match(expiry):
            raise EngramError("expires must be YYYY-MM-DD")
        try:
            datetime.strptime(expiry, "%Y-%m-%d")
        except ValueError as exc:
            raise EngramError("expires is not a real date") from exc
    return fact, reminder, expiry


def remember_fact(
    cfg: Settings,
    text: str,
    key: str | None = None,
    subject: str = "me",
    remind: str | None = None,
    expires: str | None = None,
    revive: bool = False,
    scope: str | None = None,
) -> dict:
    """Write one personal fact as a markdown memory note."""
    fact, reminder, expiry = validate_fact(text, remind, expires)
    slug = slugify(key or fact, limit=60)
    conn = sqlite.connect(cfg.db_path)
    try:
        tombstone = tombstone_store.get(conn, slug)
        if tombstone is not None:
            if not revive:
                raise EngramError(
                    f"{slug!r} was forgotten; pass revive to recreate it"
                )
            tombstone_store.remove(conn, slug)
            conn.commit()
    finally:
        conn.close()

    rel = f"{MEMORY_DIR}/{slug}.md"
    existing = resolve_note(cfg, rel)
    stamp = now()
    created = stamp
    previous: dict = {}
    supersedes = ""
    confirmations = 1
    if existing.is_file():
        previous, _ = frontmatter.split(
            existing.read_text(encoding="utf-8", errors="replace")
        )
        created = str(previous.get("created") or created)
        reminder = reminder or str(previous.get("remind") or "")
        expiry = expiry or str(previous.get("expires") or "")
        scope = scope or str(previous.get("scope") or "user")
        confirmations = int(previous.get("confirmations") or 0) + 1
        revisions = history(cfg, rel)
        supersedes = revisions[0]["sha"] if revisions else ""

    meta = {
        "type": "memory",
        "key": slug,
        "subject": subject.strip() or "me",
        "scope": validate_scope(scope),
        "created": created,
        "valid_from": stamp,
        "confirmed": stamp[:10],
        "confirmations": confirmations,
        "source": "user",
        "tags": ["memory"],
    }
    if supersedes:
        meta["supersedes"] = supersedes
    if reminder:
        meta["remind"] = reminder
    if expiry:
        meta["expires"] = expiry
    front = yaml.safe_dump(
        meta,
        allow_unicode=True,
        sort_keys=False,
    ).rstrip()
    result = write_note(cfg, rel, f"---\n{front}\n---\n{fact}\n")
    return {"path": result["path"], "key": slug, "created": created}


def _memory_rel(key: str) -> str:
    return f"{MEMORY_DIR}/{slugify(key, limit=60)}.md"


def forget_fact(cfg: Settings, key: str, reason: str = "") -> dict:
    """Move a personal fact to the trash and leave a durable tombstone."""
    rel = _memory_rel(key)
    if not resolve_note(cfg, rel).is_file():
        raise EngramError(f"nothing remembered under {key!r}")
    result = delete_note(cfg, rel)
    conn = sqlite.connect(cfg.db_path)
    try:
        tombstone_store.add(
            conn,
            slugify(key, limit=60),
            rel,
            reason.strip(),
            now(),
        )
        conn.commit()
    finally:
        conn.close()
    return {"path": rel, "trashed": result["trashed"]}


def why_fact(cfg: Settings, key: str) -> dict:
    """Provenance for one personal fact: source note and revisions."""
    rel = _memory_rel(key)
    target = resolve_note(cfg, rel)
    if not target.is_file():
        conn = sqlite.connect(cfg.db_path)
        try:
            tombstone = tombstone_store.get(
                conn, slugify(key, limit=60)
            )
        finally:
            conn.close()
        if tombstone is not None:
            return {
                "path": rel,
                "key": slugify(key, limit=60),
                "subject": "",
                "scope": "user",
                "created": tombstone["created"],
                "valid_from": "",
                "confirmed": "",
                "confirmations": 0,
                "strength": 0.0,
                "stale": False,
                "supersedes": "",
                "source": "user",
                "remind": "",
                "expires": "",
                "text": "",
                "revisions": [],
                "forgotten": True,
                "reason": tombstone["reason"],
            }
        raise EngramError(f"nothing remembered under {key!r}")
    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    today = datetime.now(UTC).date()
    confirmed = _confirmed_date(meta)
    return {
        "path": rel,
        "key": str(meta.get("key") or Path(rel).stem),
        "subject": str(meta.get("subject") or "me"),
        "scope": str(meta.get("scope") or "user"),
        "created": str(meta.get("created") or ""),
        "valid_from": str(meta.get("valid_from") or ""),
        "confirmed": confirmed.isoformat() if confirmed else "",
        "confirmations": int(meta.get("confirmations") or 0),
        "strength": _strength(confirmed, today),
        "stale": bool(confirmed and (today - confirmed).days >= STALE_DAYS),
        "supersedes": str(meta.get("supersedes") or ""),
        "source": str(meta.get("source") or ""),
        "remind": str(meta.get("remind") or ""),
        "expires": str(meta.get("expires") or ""),
        "text": body.strip()[:800],
        "revisions": history(cfg, rel),
        "forgotten": False,
        "reason": "",
    }


HALF_LIFE_DAYS = 180
STALE_DAYS = 365


def _confirmed_date(meta: dict) -> date | None:
    raw = str(meta.get("confirmed") or meta.get("created") or "")[:10]
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _strength(confirmed: date | None, today: date) -> float:
    if confirmed is None:
        return 0.0
    days = max((today - confirmed).days, 0)
    return round(0.5 ** (days / HALF_LIFE_DAYS), 3)


def _memory_note(cfg: Settings, rel: str) -> dict | None:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        return None
    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    today = datetime.now(UTC).date()
    confirmed = _confirmed_date(meta)
    return {
        "path": rel,
        "key": str(meta.get("key") or Path(rel).stem),
        "subject": str(meta.get("subject") or "me"),
        "scope": str(meta.get("scope") or "user"),
        "created": str(meta.get("created") or ""),
        "valid_from": str(meta.get("valid_from") or ""),
        "confirmed": confirmed.isoformat() if confirmed else "",
        "confirmations": int(meta.get("confirmations") or 0),
        "strength": _strength(confirmed, today),
        "stale": bool(confirmed and (today - confirmed).days >= STALE_DAYS),
        "remind": str(meta.get("remind") or ""),
        "expires": str(meta.get("expires") or ""),
        "text": body.strip()[:800],
    }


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


def _active(note: dict) -> bool:
    expires = str(note.get("expires") or "")
    return not expires or expires >= datetime.now(UTC).date().isoformat()


def recall_facts(
    conn,
    cfg: Settings,
    query: str = "",
    limit: int = 10,
    scope: str = "",
) -> list[dict]:
    """Recall personal facts by text and optional scope."""
    wanted = validate_scope(scope) if scope.strip() else ""
    if query.strip():
        seen: set[str] = set()
        items: list[dict] = []
        for hit in search(conn, cfg, query, k=max(limit * 10, 30)):
            rel = hit["path"]
            if not rel.startswith(f"{MEMORY_DIR}/") or rel in seen:
                continue
            seen.add(rel)
            note = _memory_note(cfg, rel)
            if note and _active(note) and (
                not wanted or note["scope"] == wanted
            ):
                items.append(note)
            if len(items) >= limit:
                break
        return items

    root = cfg.vault / MEMORY_DIR
    if not root.is_dir():
        return []
    items = []
    for path in sorted(root.glob("*.md"))[: max(1, limit)]:
        note = _memory_note(cfg, path.relative_to(cfg.vault).as_posix())
        if note and _active(note) and (
            not wanted or note["scope"] == wanted
        ):
            items.append(note)
    return items
