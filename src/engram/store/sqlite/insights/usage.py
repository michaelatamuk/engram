"""Model-call audit and daily usage totals."""

from __future__ import annotations

import sqlite3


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
