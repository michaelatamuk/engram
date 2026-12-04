"""Agent tool-call activity from the durable events table."""

from __future__ import annotations

import json
from datetime import UTC, datetime


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = round((len(ordered) - 1) * fraction)
    return round(ordered[max(0, min(index, len(ordered) - 1))], 1)


def summary(conn, limit: int = 500) -> dict:
    rows = conn.execute(
        "SELECT ts, ref, payload FROM events "
        "WHERE kind = 'mcp.tool' ORDER BY id DESC LIMIT ?",
        (max(1, min(limit, 2000)),),
    ).fetchall()
    tools: dict[str, dict] = {}
    agents: dict[str, dict] = {}
    durations: list[float] = []
    errors = 0
    today = datetime.now(UTC).date().isoformat()
    today_calls = 0
    for row in rows:
        try:
            payload = json.loads(row["payload"] or "{}")
        except json.JSONDecodeError:
            payload = {}
        tool = str(row["ref"])
        agent = str(payload.get("agent") or "unknown")
        duration = float(payload.get("duration_ms") or 0.0)
        ok = bool(payload.get("ok", False))
        durations.append(duration)
        if str(row["ts"]).startswith(today):
            today_calls += 1
        if not ok:
            errors += 1
        for bucket, key in ((tools, tool), (agents, agent)):
            item = bucket.setdefault(
                key, {"name": key, "calls": 0, "errors": 0, "durations": []}
            )
            item["calls"] += 1
            item["durations"].append(duration)
            if not ok:
                item["errors"] += 1

    def ranked(bucket: dict[str, dict]) -> list[dict]:
        return sorted(
            (
                {
                    "name": item["name"],
                    "calls": item["calls"],
                    "errors": item["errors"],
                    "p50_ms": _percentile(item["durations"], 0.5),
                }
                for item in bucket.values()
            ),
            key=lambda item: item["calls"],
            reverse=True,
        )[:8]

    return {
        "total": len(rows),
        "errors": errors,
        "today": today_calls,
        "p50_ms": _percentile(durations, 0.5),
        "p95_ms": _percentile(durations, 0.95),
        "by_tool": ranked(tools),
        "by_agent": ranked(agents),
    }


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
