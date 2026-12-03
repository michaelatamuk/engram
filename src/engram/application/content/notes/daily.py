"""Daily notes and the templates they are created from."""

from __future__ import annotations

import re
from datetime import date as date_type
from datetime import datetime

from ....config import Settings
from ....core.errors import EngramError
from .write import write_note

DAILY_DIR = "daily/"
TEMPLATES_DIR = ".engram/templates"
DEFAULT_TEMPLATE = """---
tags: [daily]
---

# {{date}} - {{weekday}}

## Notes

## Tasks
"""
_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def _name(raw: str) -> str:
    name = raw.strip().lower()
    if not _NAME.fullmatch(name):
        raise EngramError(
            "template names use lowercase letters, digits, dash or underscore"
        )
    return name


def template_content(cfg: Settings, name: str = "daily") -> str:
    key = _name(name)
    path = cfg.vault / TEMPLATES_DIR / f"{key}.md"
    if path.is_file():
        return path.read_text(encoding="utf-8")
    if key == "daily":
        return DEFAULT_TEMPLATE
    raise EngramError(f"no template {key!r}")


def templates(cfg: Settings) -> list[str]:
    root = cfg.vault / TEMPLATES_DIR
    names = {path.stem for path in root.glob("*.md")} if root.is_dir() else set()
    names.add("daily")
    return sorted(names)


def save_template(cfg: Settings, name: str, content: str) -> dict:
    key = _name(name)
    text = content.strip()
    if not text:
        raise EngramError("a template cannot be empty")
    root = cfg.vault / TEMPLATES_DIR
    root.mkdir(parents=True, exist_ok=True)
    (root / f"{key}.md").write_text(text + "\n", encoding="utf-8")
    return {"name": key}


def daily_note(
    cfg: Settings, day: str | None = None, template: str = "daily"
) -> dict:
    text = (day or datetime.now().date().isoformat()).strip()
    try:
        parsed = date_type.fromisoformat(text)
    except ValueError as exc:
        raise EngramError("date must look like 2026-12-03") from exc

    rel = f"{DAILY_DIR}{parsed.isoformat()}.md"
    if (cfg.vault / rel).is_file():
        return {"path": rel, "created": False}

    body = (
        template_content(cfg, template)
        .replace("{{date}}", parsed.isoformat())
        .replace("{{weekday}}", parsed.strftime("%A"))
    )
    write_note(cfg, rel, body)
    return {"path": rel, "created": True}
