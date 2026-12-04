"""Short due-task and reminder notification text."""

from __future__ import annotations

from datetime import UTC, date, datetime

from ...config import Settings
from .calendar import events


def notify_text(
    conn, cfg: Settings, now: datetime | None = None
) -> str:
    now = now or datetime.now(UTC)
    today = now.date()
    lines: list[str] = []
    for item in events(conn, cfg, now):
        try:
            when = date.fromisoformat(str(item["date"]))
        except ValueError:
            continue
        delta = (when - today).days
        if item["kind"] == "task":
            if delta < 0:
                lines.append(f"Overdue: {item['summary']} ({when.isoformat()})")
            elif delta == 0:
                lines.append(f"Today: {item['summary']}")
            elif delta <= 3:
                lines.append(f"In {delta} days: {item['summary']}")
        elif item["kind"] == "meeting":
            if 0 <= delta <= 3:
                start = str(item.get("start") or "")
                clock = start[11:16] if len(start) >= 16 else ""
                prefix = "Today" if delta == 0 else f"In {delta} days"
                where = str(item.get("location") or "")
                line = f"{prefix} {clock}: {item['summary']}".replace(
                    "  ", " "
                )
                if where:
                    line += f" ({where})"
                lines.append(line)
        elif 0 <= delta <= 7:
            lines.append(
                f"Coming up: {item['summary']} on {when.isoformat()} "
                f"(in {delta} days)"
            )
    if not lines:
        return f"engram — {today.isoformat()}\nNothing due today."
    return f"engram — {today.isoformat()}\n" + "\n".join(lines)
