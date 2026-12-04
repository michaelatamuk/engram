"""Build the daily digest and its supporting views."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ....config import Settings
from ....core import tasks as core_tasks
from ....parse import frontmatter, read_document
from ....store.sqlite import catalog as catalog_store
from ....store.sqlite import reviews as review_store
from ....store.sqlite.insights import queries as query_store
from ....store.sqlite.insights import saved as saved_store
from ...clock import now as clock_now
from ...library.reading.reviews import due_reviews
from ...retrieval.search.hybrid import _search

DIGEST_DIR = "notes/digest/"


def _digest_paths(conn) -> list[str]:
    return [
        row["path"]
        for row in catalog_store.all_files(conn)
        if not row["path"].startswith(DIGEST_DIR)
    ]


def _open_tasks(conn, cfg: Settings, limit: int = 20) -> list[dict]:
    found: list[dict] = []
    for path in _digest_paths(conn):
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue
        for task, due, repeat in core_tasks.open_tasks_with_meta(document.text):
            found.append(
                {"path": path, "task": task, "due": due, "repeat": repeat}
            )
    found.sort(key=lambda item: (item["due"] or "9999-12-31", item["path"]))
    return found[:limit]


_REMIND = re.compile(r"^(\d{2})-(\d{2})$")


def _meetings(
    conn, cfg: Settings, now: datetime, days: int = 7
) -> list[dict]:
    start = now.date().isoformat()
    end = (now.date() + timedelta(days=days)).isoformat()
    found: list[dict] = []
    for row in catalog_store.all_files(conn):
        path = row["path"]
        if not path.startswith("inbox/meetings/") or not path.endswith(".md"):
            continue
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue
        if str(document.meta.get("type") or "") != "meeting":
            continue
        if str(document.meta.get("status") or "").lower() == "cancelled":
            continue
        when = str(document.meta.get("start") or "")[:10]
        if not when or when < start or when > end:
            continue
        found.append(
            {
                "path": path,
                "summary": str(
                    document.meta.get("summary") or Path(path).stem
                ),
                "start": when,
                "location": str(document.meta.get("location") or ""),
            }
        )
    found.sort(key=lambda item: (item["start"], item["summary"]))
    return found[:10]


def _reminders(conn, cfg: Settings, now: datetime, days: int = 7) -> list[dict]:
    items: list[dict] = []
    for row in catalog_store.all_files(conn):
        path = row["path"]
        if not path.startswith("memory/"):
            continue
        try:
            meta, _ = frontmatter.split(
                (cfg.vault / path).read_text(encoding="utf-8", errors="replace")
            )
        except OSError:
            continue
        expires = str(meta.get("expires") or "").strip()
        if expires and expires < now.date().isoformat():
            continue
        match = _REMIND.match(str(meta.get("remind") or "").strip())
        if not match:
            continue
        month, day = int(match.group(1)), int(match.group(2))
        for year in (now.year, now.year + 1):
            try:
                when = datetime(year, month, day, tzinfo=UTC)
            except ValueError:
                continue
            delta = (when.date() - now.date()).days
            if delta < 0:
                continue
            if delta <= days:
                items.append(
                    {
                        "path": path,
                        "title": str(meta.get("title") or Path(path).stem),
                        "date": when.date().isoformat(),
                        "days": delta,
                    }
                )
            break
    return sorted(items, key=lambda item: (item["days"], item["path"]))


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
    viewed = query_store.viewed_paths(conn, recent)
    candidates = [path for path in paths if path not in viewed] or paths
    index = (
        int(hashlib.sha256(now.date().isoformat().encode("utf-8")).hexdigest(), 16)
        % len(candidates)
    )
    return sorted(candidates)[index]


def _saved_matches(conn, cfg: Settings) -> list[dict]:
    found: list[dict] = []
    now = datetime.now(UTC)
    for row in saved_store.saved_searches(conn):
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
        saved_store.touch_saved_search(conn, row["id"], clock_now())
    conn.commit()
    return found


def digest(conn, cfg: Settings, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    week = (now - timedelta(days=7)).isoformat(timespec="seconds")
    month = (now - timedelta(days=30)).isoformat(timespec="seconds")

    recent = [dict(row) for row in query_store.events_since(conn, week)][:20]
    review_items: list[dict] = []
    for item in due_reviews(conn, now.isoformat(timespec="seconds"), 20):
        key = f"review:{item['id']}"
        if review_store.digest_seen(conn, now.date().isoformat(), key):
            continue
        review_store.mark_digest_seen(conn, now.date().isoformat(), key)
        review_items.append(item)

    saved_items: list[dict] = []
    for item in _saved_matches(conn, cfg):
        key = f"search:{item['name']}"
        if review_store.digest_seen(conn, now.date().isoformat(), key):
            continue
        review_store.mark_digest_seen(conn, now.date().isoformat(), key)
        saved_items.append(item)
    conn.commit()

    return {
        "date": now.date().isoformat(),
        "recent": recent,
        "tasks": _open_tasks(conn, cfg),
        "meetings": _meetings(conn, cfg, now),
        "reminders": _reminders(conn, cfg, now),
        "on_this_day": _on_this_day(conn, now),
        "projects": _active_projects(cfg, recent),
        "zero_results": [
            dict(row) for row in query_store.zero_result_queries(conn, month)
        ],
        "serendipity": _serendipity(conn, now),
        "saved": saved_items,
        "reviews": review_items,
    }
