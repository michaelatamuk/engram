"""The daily digest and its supporting views."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from ..config import Settings
from ..core import tasks as core_tasks
from ..parse import frontmatter, read_document
from ..store import sqlite
from .clock import now as clock_now
from .notes import write_note
from .reading.reviews import due_reviews
from .search import _search

DIGEST_DIR = "notes/digest/"


def _digest_paths(conn) -> list[str]:
    return [
        row["path"]
        for row in sqlite.all_files(conn)
        if not row["path"].startswith(DIGEST_DIR)
    ]


def _open_tasks(conn, cfg: Settings, limit: int = 20) -> list[dict]:
    found: list[dict] = []
    for path in _digest_paths(conn):
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue
        for task in core_tasks.open_tasks(document.text):
            found.append({"path": path, "task": task})
            if len(found) >= limit:
                return found
    return found


def _on_this_day(conn, now: datetime) -> list[dict]:
    marker = now.strftime("-%m-%d")
    rows = conn.execute(
        "SELECT path, created FROM files WHERE created LIKE ? AND created NOT LIKE ?",
        (f"%{marker}%", f"{now.year}%"),
    ).fetchall()
    return [{"path": row["path"], "created": row["created"]} for row in rows]


def _active_projects(cfg: Settings, recent: list[dict]) -> list[dict]:
    seen: dict[str, set[str]] = {}
    for event in recent:
        path = event["ref"]
        try:
            meta, _ = frontmatter.split(
                (cfg.vault / path).read_text(encoding="utf-8", errors="replace")
            )
        except OSError:
            continue
        project = meta.get("project")
        if project:
            seen.setdefault(str(project), set()).add(path)

    ordered = sorted(seen.items(), key=lambda pair: len(pair[1]), reverse=True)
    return [{"project": name, "notes": len(paths)} for name, paths in ordered]


def _serendipity(conn, now: datetime) -> str | None:
    paths = [path for path in _digest_paths(conn) if not path.startswith("inbox/")]
    if not paths:
        paths = _digest_paths(conn)
    if not paths:
        return None

    recent = (now - timedelta(days=14)).isoformat(timespec="seconds")
    viewed = sqlite.viewed_paths(conn, recent)
    candidates = [path for path in paths if path not in viewed] or paths
    index = (
        int(hashlib.sha256(now.date().isoformat().encode("utf-8")).hexdigest(), 16)
        % len(candidates)
    )
    return sorted(candidates)[index]


def _saved_matches(conn, cfg: Settings) -> list[dict]:
    found: list[dict] = []
    now = datetime.now(UTC)
    for row in sqlite.saved_searches(conn):
        hits = _search(conn, cfg, row["query"], k=3)
        last_run = row["last_run"]
        stale = True
        if last_run:
            try:
                stale = (now - datetime.fromisoformat(last_run)).days >= 7
            except ValueError:
                stale = True
        found.append(
            {
                "name": row["name"],
                "query": row["query"],
                "count": len(hits),
                "top": hits[0]["path"] if hits else None,
                "stale": stale,
            }
        )
        sqlite.touch_saved_search(conn, row["id"], clock_now())
    conn.commit()
    return found


def digest(conn, cfg: Settings, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    week = (now - timedelta(days=7)).isoformat(timespec="seconds")
    month = (now - timedelta(days=30)).isoformat(timespec="seconds")

    recent = [dict(row) for row in sqlite.events_since(conn, week)][:20]
    review_items: list[dict] = []
    for item in due_reviews(conn, now.isoformat(timespec="seconds"), 20):
        key = f"review:{item['id']}"
        if sqlite.digest_seen(conn, now.date().isoformat(), key):
            continue
        sqlite.mark_digest_seen(conn, now.date().isoformat(), key)
        review_items.append(item)

    saved_items: list[dict] = []
    for item in _saved_matches(conn, cfg):
        key = f"search:{item['name']}"
        if sqlite.digest_seen(conn, now.date().isoformat(), key):
            continue
        sqlite.mark_digest_seen(conn, now.date().isoformat(), key)
        saved_items.append(item)
    conn.commit()

    return {
        "date": now.date().isoformat(),
        "recent": recent,
        "tasks": _open_tasks(conn, cfg),
        "on_this_day": _on_this_day(conn, now),
        "projects": _active_projects(cfg, recent),
        "zero_results": [
            dict(row) for row in sqlite.zero_result_queries(conn, month)
        ],
        "serendipity": _serendipity(conn, now),
        "saved": saved_items,
        "reviews": review_items,
    }


def render_digest(data: dict) -> str:
    lines = [f"# Digest {data['date']}", ""]

    def section(title: str, items: list[str]) -> None:
        if not items:
            return
        lines.append(f"## {title}")
        lines.extend(items)
        lines.append("")

    section(
        "Changed recently",
        [f"- {item['ts'][:10]} {item['kind']} {item['ref']}" for item in data["recent"]],
    )
    section(
        "Open tasks",
        [f"- [ ] {item['task']} ({item['path']})" for item in data["tasks"]],
    )
    section(
        "On this day",
        [f"- {item['created'][:10]} {item['path']}" for item in data["on_this_day"]],
    )
    section(
        "Projects in motion",
        [f"- {item['project']} ({item['notes']} notes)" for item in data["projects"]],
    )
    section(
        "Questions with no answer",
        [f"- \"{item['text']}\" ({item['attempts']}x)" for item in data["zero_results"]],
    )
    if data["serendipity"]:
        section("Worth revisiting", [f"- {data['serendipity']}"])
    section(
        "Saved searches",
        [
            f"- {item['name']}: {item['count']} results"
            + (f", top {item['top']}" if item["top"] else "")
            + (" · stale" if item.get("stale") else "")
            for item in data["saved"]
        ],
    )
    section(
        "Reviews due",
        [
            f"- “{item['quote']}” ({item['path']})"
            for item in data.get("reviews", [])
        ],
    )

    return "\n".join(lines).rstrip() + "\n"


def write_digest(cfg: Settings, data: dict) -> dict:
    return write_note(cfg, f"{DIGEST_DIR}{data['date']}.md", render_digest(data))
