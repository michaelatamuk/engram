"""Agent tool-call activity from the durable events table."""

from __future__ import annotations

import json


def activity(conn, limit: int = 50) -> list[dict]:
    rows = conn.execute(
        "SELECT ts, ref, payload FROM events "
        "WHERE kind = 'mcp.tool' ORDER BY id DESC LIMIT ?",
        (max(1, min(limit, 200)),),
    ).fetchall()
    items: list[dict] = []
    for row in rows:
        try:
            payload = json.loads(row["payload"] or "{}")
        except json.JSONDecodeError:
            payload = {}
        items.append(
            {
                "ts": str(row["ts"]),
                "tool": str(row["ref"]),
                "transport": str(payload.get("transport") or ""),
                "agent": str(payload.get("agent") or ""),
                "ok": bool(payload.get("ok", False)),
                "duration_ms": float(payload.get("duration_ms") or 0.0),
                "error": str(payload.get("error") or ""),
            }
        )
    return items
