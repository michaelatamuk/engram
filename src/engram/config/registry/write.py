"""Writing the settings file: rendering, atomic merge, backup and removal.

``values.py`` owns parsing and resolution; this module owns the mutations and
the TOML rendering they share.
"""

from __future__ import annotations

import os
from contextlib import suppress
from pathlib import Path
from typing import Any

from .registry import BY_KEY, GROUPS, SETTINGS, SETTINGS_VERSION
from .types import SettingError
from .values import file_values, parse_value, settings_file


def _toml_value(value: Any) -> str:
    if value is None:
        return '""'
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def _group_prefix(group: str) -> str:
    for setting in SETTINGS:
        if setting.group == group:
            return setting.key.split(".", 1)[0]
    return group.lower()


def dump(home: Path, values: dict[str, Any] | None = None) -> str:
    """Render the file. `values` maps technical keys to values."""
    current = file_values(home) if values is None else values
    lines = [f"schema_version = {SETTINGS_VERSION}", ""]
    for group in GROUPS:
        entries = [s for s in SETTINGS if s.group == group and s.key in current]
        if not entries:
            continue
        lines.append(f"[{_group_prefix(group)}]")
        for setting in entries:
            name = setting.key.split(".", 1)[1]
            lines.append(f"{name} = {_toml_value(current[setting.key])}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write(home: Path, updates: dict[str, Any], surface: str = "cli") -> dict[str, Any]:
    """Validate and atomically merge `updates` (technical key -> value)."""
    stored = file_values(home)
    env_locked = {
        setting.key
        for setting in SETTINGS
        if setting.env and os.getenv(setting.env) not in (None, "")
    }
    if os.getenv("ENGRAM_RERANK"):
        env_locked.update({"search.smarter_ranking", "search.ranking_engine"})

    changes: dict[str, dict[str, Any]] = {}
    for key, raw in updates.items():
        setting = BY_KEY.get(key)
        if setting is None:
            raise SettingError(f"Unknown setting: {key}")
        if key in env_locked:
            raise SettingError(
                f"{setting.label} is fixed by the environment and cannot be changed here."
            )
        value = parse_value(setting, raw)
        before = stored.get(key, setting.default_value(home))
        if before != value:
            changes[key] = {"from": before, "to": value}
            stored[key] = value

    home.mkdir(parents=True, exist_ok=True)
    path = settings_file(home)
    temporary = path.with_suffix(".toml.tmp")
    temporary.write_text(dump(home, stored), encoding="utf-8")
    if any(setting.secret for setting in SETTINGS if setting.key in stored):
        with suppress(OSError):  # Windows has no POSIX bits; the file is still user-scoped
            temporary.chmod(0o600)
    temporary.replace(path)

    return {"changes": changes, "file": str(path), "surface": surface}


def backup(home: Path) -> Path | None:
    path = settings_file(home)
    if not path.is_file():
        return None
    target = path.with_suffix(".toml.bak")
    target.write_bytes(path.read_bytes())
    return target


def remove(home: Path, key: str) -> dict[str, Any]:
    setting = BY_KEY.get(key)
    if setting is None:
        raise SettingError(f"Unknown setting: {key}")
    if setting.env and os.getenv(setting.env) not in (None, ""):
        raise SettingError(
            f"{setting.label} is fixed by the environment and cannot be changed here."
        )
    stored = file_values(home)
    before = stored.pop(key, None)
    path = settings_file(home)
    if before is not None:
        path.write_text(dump(home, stored), encoding="utf-8")
    return {"key": key, "removed": before is not None}
