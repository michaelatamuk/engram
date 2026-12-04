"""Email thread helpers for IMAP capture."""

from __future__ import annotations

import re
from email.message import Message
from email.utils import parsedate_to_datetime

import yaml

from ...config import Settings
from ...core.text.slug import slugify
from ...parse import frontmatter
from ..clock import now
from ..content.notes.paths import resolve_note
from ..content.notes.write import write_note


def received(message: Message) -> str:
    try:
        return parsedate_to_datetime(str(message.get("Date"))).date().isoformat()
    except (TypeError, ValueError):
        return now()[:10]


def _thread_key(subject: str) -> str:
    text = re.sub(r"^\s*((re|fw|fwd)\s*:\s*)+", "", subject, flags=re.I)
    return text.strip().lower()


def _thread_section(meta: dict, body: str) -> str:
    date = str(meta.get("date") or meta.get("received") or "").strip()
    sender = str(meta.get("from") or "").strip()
    header = " · ".join(part for part in (date, sender) if part) or "Message"
    return f"## {header}\n\n{body.strip()}\n"


def write_thread(
    cfg: Settings,
    conn,
    subject: str,
    meta: dict,
    body: str,
) -> str | None:
    """Create or extend an email thread note when a subject repeats."""
    key = _thread_key(subject)
    if not key:
        return None
    rows = conn.execute("SELECT path, subject FROM email_seen").fetchall()
    same = [
        row
        for row in rows
        if _thread_key(str(row["subject"] or "")) == key
    ]
    rel = f"inbox/email/threads/{slugify(key, 60)}.md"
    target = resolve_note(cfg, rel)
    if target.is_file():
        current_meta, existing = frontmatter.split(
            target.read_text(encoding="utf-8", errors="replace")
        )
        content = (
            "---\n"
            + yaml.safe_dump(
                current_meta, allow_unicode=True, sort_keys=False
            ).rstrip()
            + "\n---\n"
            + existing.strip()
            + "\n\n"
            + _thread_section(meta, body)
        )
        write_note(cfg, rel, content)
        return rel
    if not same:
        return None

    sections: list[str] = []
    for row in same:
        previous = resolve_note(cfg, str(row["path"]))
        if not previous.is_file():
            continue
        previous_meta, previous_body = frontmatter.split(
            previous.read_text(encoding="utf-8", errors="replace")
        )
        sections.append(_thread_section(previous_meta, previous_body))
    sections.append(_thread_section(meta, body))
    front = yaml.safe_dump(
        {
            "type": "email_thread",
            "thread": key,
            "subject": subject,
            "tags": ["email", "thread"],
        },
        allow_unicode=True,
        sort_keys=False,
    ).rstrip()
    write_note(
        cfg,
        rel,
        f"---\n{front}\n---\n# {subject}\n\n" + "\n\n".join(sections),
    )
    return rel
