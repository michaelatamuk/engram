"""Write a weekly review note from the current vault state."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

import yaml

from ...config import Settings
from ...core import tasks as core_tasks
from ...parse import read_document
from ...store import sqlite
from ..content.notes.write import write_note
from ..library.reading.reviews import due_reviews
from .hygiene import report as hygiene_report
from .personal_review import stale_facts


def weekly_review_due(
    now: datetime, last: str, at: str = "08:00"
) -> bool:
    if now.weekday() != 0 or now.strftime("%H:%M") < at:
        return False
    iso = now.isocalendar()
    return last != f"{iso.year}-W{iso.week:02d}"


def _range(today: date) -> tuple[date, date, str]:
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    iso = today.isocalendar()
    return start, end, f"{iso.year}-W{iso.week:02d}"


def _week_notes(conn, start: date, end: date, exclude: str) -> list[dict]:
    begin = datetime.combine(start, time.min, tzinfo=UTC).timestamp()
    finish = datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC)
    rows = conn.execute(
        "SELECT path, mtime FROM files WHERE mtime >= ? AND mtime < ? "
        "ORDER BY mtime DESC",
        (begin, finish.timestamp()),
    ).fetchall()
    return [
        {"path": row["path"]}
        for row in rows
        if row["path"] not in {exclude, "reviews/"}
        and row["path"].endswith(".md")
        and not row["path"].startswith("reviews/")
    ]


def _open_tasks(cfg: Settings, limit: int = 20) -> list[dict]:
    found: list[dict] = []
    for path in sorted(cfg.vault.rglob("*.md")):
        rel = path.relative_to(cfg.vault).as_posix()
        if rel.startswith((".engram-trash", "reviews/")):
            continue
        try:
            document = read_document(path)
        except OSError:
            continue
        for text, due, repeat in core_tasks.open_tasks_with_meta(document.text):
            found.append(
                {"path": rel, "task": text, "due": due, "repeat": repeat}
            )
    found.sort(key=lambda item: (item["due"] or "9999-12-31", item["path"]))
    return found[:limit]


def weekly_review(cfg: Settings) -> dict:
    today = datetime.now(UTC).date()
    start, end, week = _range(today)
    rel = f"reviews/week-{week}.md"
    conn = sqlite.connect(cfg.db_path)
    try:
        notes = _week_notes(conn, start, end, rel)
        reviews = [
            dict(item)
            for item in due_reviews(
                conn,
                datetime.now(UTC).isoformat(timespec="seconds"),
                8,
            )
        ]
        health = hygiene_report(conn, cfg)
    finally:
        conn.close()
    tasks = _open_tasks(cfg)
    facts = stale_facts(cfg, limit=8)
    title = f"Week {week}"
    meta = {
        "type": "weekly-review",
        "title": title,
        "week": week,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "tags": ["review", "weekly"],
    }
    lines = [
        f"# {title}",
        "",
        f"{start.isoformat()} – {end.isoformat()}",
        "",
        "## Notes this week",
        "",
        *[f"- [[{item['path']}]]" for item in notes[:20]],
        "",
        "## Open tasks",
        "",
    ]
    if tasks:
        for item in tasks:
            extra = ""
            if item["due"]:
                extra += f" @due({item['due']})"
            if item["repeat"]:
                extra += f" @repeat({item['repeat']})"
            lines.append(f"- [ ] {item['task']}{extra}")
    else:
        lines.append("Nothing open.")
    lines.extend(["", "## Facts to review", ""])
    if facts:
        lines.extend(
            f"- {item['key']}: {item['text'][:160]}" for item in facts
        )
    else:
        lines.append("Nothing stale.")
    lines.extend(["", "## Reviews due", ""])
    if reviews:
        lines.extend(
            f"- {item.get('quote', '')} — {item.get('path', '')}"
            for item in reviews
        )
    else:
        lines.append("Nothing due.")
    counts = health["counts"]
    lines.extend(
        [
            "",
            "## Vault health",
            "",
            f"- files: {health['files']}",
            f"- duplicates: {counts['duplicates']}",
            f"- missing links: {counts['missing_links']}",
            f"- broken links: {counts['broken_links']}",
            f"- orphans: {counts['orphans']}",
            f"- stale notes: {counts['stale']}",
            "",
        ]
    )
    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    write_note(cfg, rel, f"---\n{front}\n---\n" + "\n".join(lines))
    return {
        "path": rel,
        "week": week,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "notes": len(notes),
        "tasks": len(tasks),
    }
