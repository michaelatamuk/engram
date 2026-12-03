"""SQLite storage: connection, schema, and the statements we need."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Sequence
from pathlib import Path

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")
_MIGRATIONS_DIR = Path(__file__).with_name("migrations")
BASELINE_VERSION = 1
_MIGRATION_LOCK = threading.Lock()


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with _MIGRATION_LOCK:
            conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
            apply_migrations(conn)
    except Exception:
        conn.close()
        raise
    return conn


def apply_migrations(
    conn: sqlite3.Connection, migrations_dir: Path | None = None
) -> list[int]:
    directory = migrations_dir or _MIGRATIONS_DIR
    current = int(meta_get(conn, "schema_version") or 0)
    if current == 0:
        meta_set(conn, "schema_version", str(BASELINE_VERSION))
        current = BASELINE_VERSION

    applied: list[int] = []
    if not directory.is_dir():
        conn.commit()
        return applied

    for path in sorted(directory.glob("[0-9]*.sql")):
        try:
            version = int(path.name.split("_", 1)[0])
        except ValueError:
            continue
        if version <= current:
            continue
        conn.executescript(path.read_text(encoding="utf-8"))
        meta_set(conn, "schema_version", str(version))
        current = version
        applied.append(version)

    conn.commit()
    return applied


def latest_version(migrations_dir: Path | None = None) -> int:
    """Highest migration version on disk, at least the baseline."""
    directory = migrations_dir or _MIGRATIONS_DIR
    version = BASELINE_VERSION
    if directory.is_dir():
        for path in directory.glob("[0-9]*.sql"):
            try:
                version = max(version, int(path.name.split("_", 1)[0]))
            except ValueError:
                continue
    return version


# ---------------------------------------------------------------- meta
def meta_get(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def meta_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )


def reset(conn: sqlite3.Connection) -> None:
    """Drop derived data only; durable tables and the schema version stay.

    See ADR-0001: knowledge that is not derivable (events, revisions,
    highlights, proposals) must survive a rebuild.
    """
    for table in ("vectors", "chunks_fts", "chunks", "files"):
        conn.execute(f"DELETE FROM {table}")
    # The fingerprint describes the index that no longer exists.
    conn.execute("DELETE FROM meta WHERE key = 'embed_model'")
    conn.commit()


def counts(conn: sqlite3.Connection) -> dict[str, int]:
    def one(sql: str) -> int:
        return conn.execute(sql).fetchone()[0]

    return {
        "files": one("SELECT COUNT(*) FROM files"),
        "chunks": one("SELECT COUNT(*) FROM chunks"),
        "vectors": one("SELECT COUNT(*) FROM vectors"),
    }


# --------------------------------------------------------------- files
def find_file(conn: sqlite3.Connection, path: str) -> sqlite3.Row | None:
    return conn.execute("SELECT id, sha FROM files WHERE path = ?", (path,)).fetchone()


def save_file(
    conn: sqlite3.Connection,
    path: str,
    mtime: float,
    sha: str,
    created: str | None = None,
) -> tuple[int, bool]:
    """Insert or update a file row. Returns ``(id, created)``."""
    row = find_file(conn, path)
    if row:
        conn.execute(
            "UPDATE files SET mtime = ?, sha = ?, created = ? WHERE id = ?",
            (mtime, sha, created, row["id"]),
        )
        return int(row["id"]), False

    cursor = conn.execute(
        "INSERT INTO files(path, mtime, sha, created) VALUES (?, ?, ?, ?)",
        (path, mtime, sha, created),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new file")
    return int(cursor.lastrowid), True


def replace_tags(
    conn: sqlite3.Connection, file_id: int, tags: tuple[str, ...]
) -> None:
    conn.execute("DELETE FROM tags WHERE file_id = ?", (file_id,))
    for tag in tags:
        conn.execute(
            "INSERT OR IGNORE INTO tags(file_id, tag) VALUES (?, ?)", (file_id, tag)
        )


# -------------------------------------------------------------- chunks
def drop_chunks(conn: sqlite3.Connection, file_id: int) -> int:
    ids = [row[0] for row in conn.execute(
        "SELECT id FROM chunks WHERE file_id = ?", (file_id,)
    )]
    for chunk_id in ids:
        conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
        conn.execute("DELETE FROM vectors WHERE chunk_id = ?", (chunk_id,))
    conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))
    return len(ids)


def all_files(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT id, path, sha FROM files").fetchall()


def delete_file(conn: sqlite3.Connection, file_id: int) -> None:
    """Remove a file and everything derived from it. FTS has no FK, so it goes first."""
    drop_chunks(conn, file_id)
    conn.execute("DELETE FROM files WHERE id = ?", (file_id,))


def add_chunk(
    conn: sqlite3.Connection,
    file_id: int,
    order: int,
    heading: str,
    text: str,
    fingerprint: int = 0,
    start_off: int | None = None,
    end_off: int | None = None,
    annotation_id: int | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO chunks(file_id, ord, heading, text, simhash, start_off, "
        "end_off, annotation_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            file_id,
            order,
            heading,
            text,
            fingerprint,
            start_off,
            end_off,
            annotation_id,
        ),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new chunk")
    chunk_id = int(cursor.lastrowid)
    conn.execute(
        "INSERT INTO chunks_fts(rowid, text, heading) VALUES (?, ?, ?)",
        (chunk_id, text, heading),
    )
    return chunk_id


def load_hits(conn: sqlite3.Connection, chunk_ids: Sequence[int]) -> list[sqlite3.Row]:
    if not chunk_ids:
        return []
    placeholders = ",".join("?" * len(chunk_ids))
    return conn.execute(
        f"""
        SELECT c.id, c.heading, c.text, c.simhash, c.start_off, c.end_off, f.path
        FROM chunks c
        JOIN files f ON f.id = c.file_id
        WHERE c.id IN ({placeholders})
        """,
        list(chunk_ids),
    ).fetchall()


def fts_search(conn: sqlite3.Connection, query: str, limit: int) -> list[int]:
    rows = conn.execute(
        "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? "
        "ORDER BY bm25(chunks_fts) LIMIT ?",
        (query, limit),
    ).fetchall()
    return [row[0] for row in rows]


# ------------------------------------------------------------- vectors
def put_vector(
    conn: sqlite3.Connection, chunk_id: int, dim: int, blob: bytes
) -> None:
    conn.execute(
        "INSERT INTO vectors(chunk_id, dim, data) VALUES (?, ?, ?)",
        (chunk_id, dim, blob),
    )


def all_vectors(
    conn: sqlite3.Connection,
) -> tuple[tuple[int, int], list[tuple[int, int, bytes]]]:
    """Every stored vector plus a cheap stamp for cache invalidation."""
    count, top = conn.execute(
        "SELECT COUNT(*), COALESCE(MAX(chunk_id), 0) FROM vectors"
    ).fetchone()
    rows = conn.execute(
        """
        SELECT v.chunk_id, c.file_id, v.data
        FROM vectors v
        JOIN chunks c ON c.id = v.chunk_id
        ORDER BY v.chunk_id
        """
    ).fetchall()
    return (count, top), [(row[0], row[1], row[2]) for row in rows]


def file_ids_for(
    conn: sqlite3.Connection,
    path: str | None = None,
    tags: tuple[str, ...] = (),
    after: str | None = None,
    before: str | None = None,
) -> set[int] | None:
    """Files matching structured filters, or None when there are none."""
    clauses: list[str] = []
    params: list[object] = []

    if path:
        clauses.append("path LIKE ?")
        params.append(f"%{path}%")
    if after:
        clauses.append("COALESCE(created, '') >= ?")
        params.append(after)
    if before:
        clauses.append("COALESCE(created, '') <= ?")
        params.append(before)
    for tag in tags:
        clauses.append(
            "EXISTS (SELECT 1 FROM tags t WHERE t.file_id = files.id AND t.tag = ?)"
        )
        params.append(tag)

    if not clauses:
        return None

    sql = "SELECT id FROM files WHERE " + " AND ".join(clauses)
    return {row[0] for row in conn.execute(sql, params)}


def chunks_with_term(
    conn: sqlite3.Connection,
    term: str,
    file_ids: set[int] | None = None,
    limit: int = 5000,
) -> list[sqlite3.Row]:
    """Chunks containing the literal term, for exhaustive match counting."""
    sql = """
        SELECT c.id, c.heading, c.text, f.path
        FROM chunks c
        JOIN files f ON f.id = c.file_id
        WHERE instr(lower(c.text), lower(?)) > 0
    """
    params: list[object] = [term]

    if file_ids is not None:
        if not file_ids:
            return []
        sql += f" AND c.file_id IN ({','.join('?' * len(file_ids))})"
        params.extend(file_ids)

    sql += " ORDER BY f.path, c.ord LIMIT ?"
    params.append(limit)
    return conn.execute(sql, params).fetchall()


# ------------------------------------------------------------ captures
def find_capture(conn: sqlite3.Connection, content_sha: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT content_sha, path, created FROM captures WHERE content_sha = ?",
        (content_sha,),
    ).fetchone()


def save_capture(
    conn: sqlite3.Connection, content_sha: str, path: str, created: str
) -> None:
    conn.execute(
        "INSERT INTO captures(content_sha, path, created) VALUES (?, ?, ?) "
        "ON CONFLICT(content_sha) DO UPDATE SET path = excluded.path, "
        "created = excluded.created",
        (content_sha, path, created),
    )


# --------------------------------------------------------------- memory
def add_event(
    conn: sqlite3.Connection, ts: str, kind: str, ref: str, payload: str = "{}"
) -> None:
    conn.execute(
        "INSERT INTO events(ts, kind, ref, payload) VALUES (?, ?, ?, ?)",
        (ts, kind, ref, payload),
    )


def recent_events(conn: sqlite3.Connection, limit: int = 20) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT ts, kind, ref FROM events ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()


def upsert_entity(
    conn: sqlite3.Connection, name: str, display: str, kind: str = "term"
) -> int:
    row = conn.execute("SELECT id FROM entities WHERE name = ?", (name,)).fetchone()
    if row is not None:
        return int(row["id"])

    cursor = conn.execute(
        "INSERT INTO entities(name, display, kind) VALUES (?, ?, ?)",
        (name, display, kind),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new entity")
    return int(cursor.lastrowid)


def clear_memory(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM mentions")
    conn.execute("DELETE FROM entities")


def replace_mentions(
    conn: sqlite3.Connection, path: str, entries: list[tuple[int, str, str | None]]
) -> None:
    conn.execute("DELETE FROM mentions WHERE path = ?", (path,))
    for entity_id, snippet, created in entries:
        conn.execute(
            "INSERT OR IGNORE INTO mentions(entity_id, path, snippet, created) "
            "VALUES (?, ?, ?, ?)",
            (entity_id, path, snippet, created),
        )


def entity_row(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM entities WHERE name = ?", (name,)).fetchone()


def entity_mentions(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT m.path, m.snippet, m.created
        FROM mentions m
        JOIN entities e ON e.id = m.entity_id
        WHERE e.name = ?
        ORDER BY COALESCE(m.created, ''), m.path
        """,
        (name,),
    ).fetchall()


def all_entities(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT name, display, kind, salience, pinned FROM entities "
        "ORDER BY salience DESC, display ASC LIMIT ?",
        (limit,),
    ).fetchall()


def set_salience(conn: sqlite3.Connection, entity_id: int, value: float) -> None:
    conn.execute("UPDATE entities SET salience = ? WHERE id = ?", (value, entity_id))


def entity_pinned(conn: sqlite3.Connection, entity_id: int) -> bool:
    row = conn.execute(
        "SELECT pinned FROM entities WHERE id = ?", (entity_id,)
    ).fetchone()
    return bool(row["pinned"]) if row else False


def set_pinned(conn: sqlite3.Connection, name: str, pinned: bool) -> None:
    conn.execute(
        "UPDATE entities SET pinned = ? WHERE name = ?", (1 if pinned else 0, name)
    )


def path_salience(conn: sqlite3.Connection) -> dict[str, float]:
    rows = conn.execute(
        "SELECT m.path, MAX(e.salience) AS value FROM mentions m "
        "JOIN entities e ON e.id = m.entity_id GROUP BY m.path"
    ).fetchall()
    return {row["path"]: float(row["value"]) for row in rows}


# ---------------------------------------------------------------- links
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


# ------------------------------------------------------------ revisions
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


# ----------------------------------------------------------- proposals
def add_proposal(
    conn: sqlite3.Connection,
    signature: str,
    kind: str,
    payload: str,
    evidence: str,
    model: str,
    created: str,
) -> bool:
    """Insert unless this exact proposal was seen before, accepted or rejected."""
    cursor = conn.execute(
        "INSERT OR IGNORE INTO proposals(signature, kind, payload, evidence, model, created) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (signature, kind, payload, evidence, model, created),
    )
    return cursor.rowcount > 0


def pending_proposals(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM proposals WHERE status = 'pending' ORDER BY id LIMIT ?",
        (limit,),
    ).fetchall()


def proposal(conn: sqlite3.Connection, proposal_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM proposals WHERE id = ?", (proposal_id,)
    ).fetchone()


def set_proposal_status(
    conn: sqlite3.Connection, proposal_id: int, status: str
) -> None:
    conn.execute(
        "UPDATE proposals SET status = ? WHERE id = ?", (status, proposal_id)
    )


# --------------------------------------------------------- resurfacing
def log_query(
    conn: sqlite3.Connection,
    ts: str,
    text: str,
    kind: str,
    result_count: int,
) -> None:
    conn.execute(
        "INSERT INTO queries(ts, text, kind, result_count) VALUES (?, ?, ?, ?)",
        (ts, text, kind, result_count),
    )


def zero_result_queries(
    conn: sqlite3.Connection, since: str, limit: int = 10
) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT text, MAX(ts) AS ts, COUNT(*) AS attempts
        FROM queries
        WHERE result_count = 0 AND ts >= ? AND text <> ''
        GROUP BY text
        ORDER BY attempts DESC, ts DESC
        LIMIT ?
        """,
        (since, limit),
    ).fetchall()


def events_since(conn: sqlite3.Connection, since: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT ts, kind, ref FROM events WHERE ts >= ? ORDER BY ts DESC",
        (since,),
    ).fetchall()


def record_view(conn: sqlite3.Connection, path: str, ts: str) -> None:
    conn.execute(
        "INSERT INTO note_views(path, ts, count) VALUES (?, ?, 1) "
        "ON CONFLICT(path) DO UPDATE SET ts = excluded.ts, count = count + 1",
        (path, ts),
    )


def viewed_paths(conn: sqlite3.Connection, since: str) -> set[str]:
    rows = conn.execute(
        "SELECT path FROM note_views WHERE ts >= ?", (since,)
    ).fetchall()
    return {row["path"] for row in rows}


def add_saved_search(
    conn: sqlite3.Connection, name: str, query: str, created: str
) -> None:
    conn.execute(
        "INSERT INTO saved_searches(name, query, created) VALUES (?, ?, ?) "
        "ON CONFLICT(name) DO UPDATE SET query = excluded.query",
        (name, query, created),
    )


def saved_searches(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, query, created, last_run, frequency, last_research "
        "FROM saved_searches ORDER BY name"
    ).fetchall()


def remove_saved_search(conn: sqlite3.Connection, name: str) -> int:
    return conn.execute("DELETE FROM saved_searches WHERE name = ?", (name,)).rowcount


def touch_saved_search(conn: sqlite3.Connection, search_id: int, ts: str) -> None:
    conn.execute(
        "UPDATE saved_searches SET last_run = ? WHERE id = ?", (ts, search_id)
    )


# ------------------------------------------------------------ feedback
def add_feedback(
    conn: sqlite3.Connection,
    ts: str,
    question: str,
    useful: bool,
    sources: str,
) -> None:
    conn.execute(
        "INSERT INTO feedback(ts, question, useful, sources) VALUES (?, ?, ?, ?)",
        (ts, question, 1 if useful else 0, sources),
    )


def useful_questions(conn: sqlite3.Connection, limit: int = 200) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT question, sources FROM feedback WHERE useful = 1 "
        "ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()


# ------------------------------------------------------------ annotations
def add_annotation(
    conn: sqlite3.Connection,
    path: str,
    quote: str,
    start_off: int | None,
    end_off: int | None,
    comment: str,
    created: str,
    color: str = "amber",
    page: int | None = None,
    rects: str | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO annotations(path, quote, start_off, end_off, comment, "
        "created, color, page, rects) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (path, quote, start_off, end_off, comment, created, color, page, rects),
    )
    return int(cursor.lastrowid or 0)


def annotations_for(conn: sqlite3.Connection, path: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, path, quote, start_off, end_off, comment, created, "
        "color, orphaned, page, rects "
        "FROM annotations WHERE path = ? ORDER BY id DESC",
        (path,),
    ).fetchall()


def annotation(conn: sqlite3.Connection, annotation_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, path, quote, start_off, end_off, comment, created, "
        "color, orphaned, page, rects FROM annotations WHERE id = ?",
        (annotation_id,),
    ).fetchone()


def all_annotations(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, path, quote, start_off, end_off, comment, created, "
        "color, orphaned, page, rects FROM annotations ORDER BY id DESC"
    ).fetchall()


def update_annotation_anchor(
    conn: sqlite3.Connection,
    annotation_id: int,
    start_off: int | None,
    end_off: int | None,
    orphaned: bool,
) -> None:
    conn.execute(
        "UPDATE annotations SET start_off = ?, end_off = ?, orphaned = ? "
        "WHERE id = ?",
        (start_off, end_off, 1 if orphaned else 0, annotation_id),
    )


def delete_annotation(conn: sqlite3.Connection, annotation_id: int) -> int:
    return conn.execute(
        "DELETE FROM annotations WHERE id = ?", (annotation_id,)
    ).rowcount


def annotation_count(conn: sqlite3.Connection, path: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS total FROM annotations WHERE path = ?", (path,)
    ).fetchone()
    return int(row["total"] if row else 0)


# ------------------------------------------------------------ properties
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


# ------------------------------------------------------------ model calls
def add_model_call(
    conn: sqlite3.Connection,
    ts: str,
    model: str,
    purpose: str,
    prompt_hash: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: int,
) -> None:
    conn.execute(
        "INSERT INTO model_calls(ts, model, purpose, prompt_hash, "
        "prompt_tokens, completion_tokens, latency_ms) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            ts,
            model,
            purpose,
            prompt_hash,
            prompt_tokens,
            completion_tokens,
            latency_ms,
        ),
    )


def usage_by_day(conn: sqlite3.Connection, days: int = 30) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT substr(ts, 1, 10) AS day, purpose, model, "
        "COUNT(*) AS calls, SUM(prompt_tokens) AS prompt_tokens, "
        "SUM(completion_tokens) AS completion_tokens, "
        "SUM(latency_ms) AS latency_ms "
        "FROM model_calls WHERE ts >= date('now', ?) "
        "GROUP BY day, purpose, model ORDER BY day DESC",
        (f"-{max(days, 1)} days",),
    ).fetchall()


# ------------------------------------------------------------- reviews
def add_review(
    conn: sqlite3.Connection,
    annotation_id: int,
    due: str,
    interval: int,
    created: str,
) -> int:
    cursor = conn.execute(
        "INSERT INTO reviews(annotation_id, due, interval, created) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(annotation_id) DO UPDATE SET due = excluded.due, "
        "interval = excluded.interval",
        (annotation_id, due, interval, created),
    )
    return int(cursor.lastrowid or 0)


def review_for(conn: sqlite3.Connection, annotation_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT r.*, a.path, a.quote, a.comment, a.orphaned "
        "FROM reviews r JOIN annotations a ON a.id = r.annotation_id "
        "WHERE r.annotation_id = ?",
        (annotation_id,),
    ).fetchone()


def due_reviews(
    conn: sqlite3.Connection, now: str, limit: int = 20
) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT r.id, r.annotation_id, r.due, r.interval, r.streak, "
        "a.path, a.quote, a.comment, a.orphaned "
        "FROM reviews r JOIN annotations a ON a.id = r.annotation_id "
        "WHERE r.due <= ? ORDER BY r.due ASC LIMIT ?",
        (now, limit),
    ).fetchall()


def update_review(
    conn: sqlite3.Connection,
    review_id: int,
    due: str,
    interval: int,
    streak: int,
    last_result: str,
) -> None:
    conn.execute(
        "UPDATE reviews SET due = ?, interval = ?, streak = ?, "
        "last_result = ? WHERE id = ?",
        (due, interval, streak, last_result, review_id),
    )


def review_by_id(conn: sqlite3.Connection, review_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT r.*, a.path, a.quote, a.comment "
        "FROM reviews r JOIN annotations a ON a.id = r.annotation_id "
        "WHERE r.id = ?",
        (review_id,),
    ).fetchone()


def digest_seen(conn: sqlite3.Connection, day: str, item: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM digest_seen WHERE day = ? AND item = ?", (day, item)
    ).fetchone()
    return row is not None


def mark_digest_seen(conn: sqlite3.Connection, day: str, item: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO digest_seen(day, item) VALUES (?, ?)", (day, item)
    )


def chunk_for_annotation(
    conn: sqlite3.Connection, annotation_id: int
) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id FROM chunks WHERE annotation_id = ?", (annotation_id,)
    ).fetchone()


def delete_chunk(conn: sqlite3.Connection, chunk_id: int) -> None:
    conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
    conn.execute("DELETE FROM vectors WHERE chunk_id = ?", (chunk_id,))
    conn.execute("DELETE FROM chunks WHERE id = ?", (chunk_id,))

def orphan_annotations(conn: sqlite3.Connection, path: str) -> None:
    conn.execute(
        "UPDATE annotations SET orphaned = 1 WHERE path = ?", (path,)
    )


def set_saved_frequency(
    conn: sqlite3.Connection, name: str, frequency: str
) -> int:
    return conn.execute(
        "UPDATE saved_searches SET frequency = ? WHERE name = ?",
        (frequency, name),
    ).rowcount


def touch_research(conn: sqlite3.Connection, search_id: int, ts: str) -> None:
    conn.execute(
        "UPDATE saved_searches SET last_research = ? WHERE id = ?",
        (ts, search_id),
    )


def research_seen(conn: sqlite3.Connection, query: str) -> set[str]:
    return {
        row["path"]
        for row in conn.execute(
            "SELECT path FROM research_seen WHERE query = ?", (query,)
        )
    }


def mark_research_seen(
    conn: sqlite3.Connection, query: str, path: str, ts: str
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO research_seen(query, path, seen) VALUES (?, ?, ?)",
        (query, path, ts),
    )
