"""Durable MCP tokens; only the hash is stored."""

from __future__ import annotations

import sqlite3


def add(
    conn: sqlite3.Connection,
    name: str,
    token_hash: str,
    scopes: str,
    created: str,
) -> None:
    conn.execute(
        "INSERT INTO mcp_tokens(name, token_hash, scopes, created) "
        "VALUES (?, ?, ?, ?)",
        (name, token_hash, scopes, created),
    )


def list_all(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, scopes, created, last_used, revoked "
        "FROM mcp_tokens ORDER BY id"
    ).fetchall()


def by_hash(conn: sqlite3.Connection, token_hash: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM mcp_tokens WHERE token_hash = ?", (token_hash,)
    ).fetchone()


def touch(conn: sqlite3.Connection, token_id: int, stamp: str) -> None:
    conn.execute(
        "UPDATE mcp_tokens SET last_used = ? WHERE id = ?", (stamp, token_id)
    )


def revoke(conn: sqlite3.Connection, name: str) -> bool:
    cursor = conn.execute(
        "UPDATE mcp_tokens SET revoked = 1 WHERE name = ? AND revoked = 0",
        (name,),
    )
    return cursor.rowcount > 0
