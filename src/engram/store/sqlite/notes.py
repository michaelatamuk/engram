"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


def replace_links(
    conn: sqlite3.Connection,
    src: str,
    links: list[tuple[str, str | None, str | None]],
) -> None:
    conn.execute("DELETE FROM links WHERE src = ?", (src,))
    for dst, anchor, alias in links:
        conn.execute(
            "INSERT OR IGNORE INTO links(src, dst, anchor, alias) VALUES (?, ?, ?, ?)",
            (src, dst, anchor, alias),
        )


def links_to(conn: sqlite3.Connection, targets: set[str]) -> list[sqlite3.Row]:
    if not targets:
        return []
    placeholders = ",".join("?" * len(targets))
    return conn.execute(
        f"SELECT src, dst, alias FROM links WHERE dst IN ({placeholders}) "
        "ORDER BY src",
        list(targets),
    ).fetchall()


def links_from(conn: sqlite3.Connection, src: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT dst, anchor, alias FROM links WHERE src = ? ORDER BY dst", (src,)
    ).fetchall()


def all_links(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT src, dst, alias FROM links ORDER BY src, dst").fetchall()


def rename_link_target(
    conn: sqlite3.Connection, old: str, new: str
) -> int:
    cursor = conn.execute("UPDATE links SET dst = ? WHERE dst = ?", (new, old))
    return cursor.rowcount


def add_revision(
    conn: sqlite3.Connection, path: str, sha: str, content: str, created: str
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO revisions(path, sha, content, created) VALUES (?, ?, ?, ?)",
        (path, sha, content, created),
    )


def revisions(conn: sqlite3.Connection, path: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT sha, created FROM revisions WHERE path = ? ORDER BY id DESC",
        (path,),
    ).fetchall()


def revision_content(
    conn: sqlite3.Connection, path: str, sha: str
) -> str | None:
    row = conn.execute(
        "SELECT content FROM revisions WHERE path = ? AND sha = ?", (path, sha)
    ).fetchone()
    return row["content"] if row else None


def prune_revisions(conn: sqlite3.Connection, path: str, keep: int) -> None:
    conn.execute(
        """
        DELETE FROM revisions
        WHERE path = ? AND id NOT IN (
          SELECT id FROM revisions WHERE path = ? ORDER BY id DESC LIMIT ?
        )
        """,
        (path, path, keep),
    )


def replace_properties(
    conn: sqlite3.Connection, path: str, values: list[tuple[str, str]]
) -> None:
    conn.execute("DELETE FROM properties WHERE path = ?", (path,))
    conn.executemany(
        "INSERT OR IGNORE INTO properties(path, name, value) VALUES (?, ?, ?)",
        [(path, name, value) for name, value in values],
    )


def properties_for(conn: sqlite3.Connection, path: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT name, value FROM properties WHERE path = ? ORDER BY name",
        (path,),
    ).fetchall()


def paths_with_property(
    conn: sqlite3.Connection, name: str, value: str
) -> set[str]:
    return {
        row["path"]
        for row in conn.execute(
            "SELECT path FROM properties WHERE name = ? AND value = ?",
            (name, value),
        )
    }


def note_list(
    conn: sqlite3.Connection,
    required: list[tuple[str, str]],
    sort: str = "path",
) -> list[sqlite3.Row]:
    """Files matching every (name, value) pair, ordered for the notes list."""
    clauses: list[str] = []
    params: list[object] = []
    for name, value in required:
        clauses.append(
            "EXISTS (SELECT 1 FROM properties p WHERE p.path = files.path "
            "AND p.name = ? AND p.value = ?)"
        )
        params.extend([name, value])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order = {
        "path": "path ASC",
        "-path": "path DESC",
        "modified": "mtime ASC",
        "-modified": "mtime DESC",
        "created": "COALESCE(created, '') ASC",
        "-created": "COALESCE(created, '') DESC",
    }.get(sort, "path ASC")

    return conn.execute(
        f"SELECT id, path, created, mtime FROM files {where} ORDER BY {order}",  # noqa: S608 - fixed fragments
        params,
    ).fetchall()


def all_properties(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT path, value FROM properties WHERE name = ? ORDER BY path",
        (name,),
    ).fetchall()


def property_values(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT path, name, value FROM properties ORDER BY path, name, value"
    ).fetchall()
