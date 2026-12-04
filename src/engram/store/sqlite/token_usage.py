"""Per-agent MCP call counts."""

from __future__ import annotations

import sqlite3


def calls(conn: sqlite3.Connection, agent: str, day: str) -> int:
    row = conn.execute(
        "SELECT calls FROM mcp_usage WHERE agent = ? AND day = ?",
        (agent, day),
    ).fetchone()
    return int(row["calls"]) if row else 0


def bump(conn: sqlite3.Connection, agent: str, day: str) -> int:
    conn.execute(
        "INSERT INTO mcp_usage(agent, day, calls) VALUES (?, ?, 1) "
        "ON CONFLICT(agent, day) DO UPDATE SET calls = calls + 1",
        (agent, day),
    )
    return calls(conn, agent, day)


def all_today(conn: sqlite3.Connection, day: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT agent, calls FROM mcp_usage WHERE day = ?", (day,)
    ).fetchall()
    return {row["agent"]: int(row["calls"]) for row in rows}
