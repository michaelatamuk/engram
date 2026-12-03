"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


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
