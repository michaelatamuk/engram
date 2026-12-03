"""Group notes by the month they were created."""

from __future__ import annotations

from datetime import UTC, datetime

from ...config import Settings


def timeline(conn, cfg: Settings, tag: str | None = None) -> list[dict]:
    rows = conn.execute(
        """
        SELECT f.path, COALESCE(f.created, '') AS created, f.mtime
        FROM files f
        WHERE ? IS NULL OR EXISTS (
            SELECT 1 FROM tags t WHERE t.file_id = f.id AND t.tag = ?
        )
        ORDER BY COALESCE(f.created, '') DESC, f.path
        """,
        (tag, tag),
    ).fetchall()

    months: dict[str, list[dict]] = {}
    for row in rows:
        stamp = row["created"][:10] or datetime.fromtimestamp(
            row["mtime"], UTC
        ).date().isoformat()
        months.setdefault(stamp[:7], []).append(
            {"path": row["path"], "date": stamp}
        )

    return [
        {"month": month, "items": items}
        for month, items in sorted(months.items(), reverse=True)
    ]
