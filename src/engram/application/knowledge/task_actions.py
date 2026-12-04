"""Complete a markdown task and advance repeating ones."""

from __future__ import annotations

from datetime import date

from ...config import Settings
from ...core import tasks as core_tasks
from ...core.errors import EngramError
from ..clock import now
from ..content.notes.paths import resolve_note
from ..content.notes.write import write_note


def complete_task(cfg: Settings, path: str, task: str) -> dict:
    """Tick a task off, or move a repeating task to its next due date."""
    rel = path.strip()
    wanted = task.strip()
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"note {rel!r} not found")
    text = target.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    today = date.fromisoformat(now()[:10])
    for index, line in enumerate(lines):
        parts = core_tasks.task_parts(line)
        if not parts or parts[0] or parts[1] != wanted:
            continue
        _, _, due, repeat = parts
        if repeat:
            following = core_tasks.next_due(due, repeat, today)
            lines[index] = core_tasks.rewrite_task(
                line, done=False, due=following, repeat=repeat
            )
            result = {
                "path": rel,
                "task": wanted,
                "completed": False,
                "due": following,
                "repeat": repeat,
            }
        else:
            lines[index] = core_tasks.rewrite_task(line, done=True, due=due)
            result = {
                "path": rel,
                "task": wanted,
                "completed": True,
                "due": "",
                "repeat": "",
            }
        content = "\n".join(lines)
        if text.endswith("\n"):
            content += "\n"
        write_note(cfg, rel, content)
        return result
    raise EngramError(f"open task {task!r} not found in {path!r}")
