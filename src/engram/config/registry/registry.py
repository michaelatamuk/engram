"""The single registry of settings, aggregated from the domain groups.

CLI, API and GUI read this list. Labels and help are primary copy: keep them
free of implementation words (see docs/gui.md for the dictionary).
"""

from __future__ import annotations

import os
import tomllib
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

from .groups.answers import ANSWERS_SETTINGS
from .groups.appearance import APPEARANCE_SETTINGS
from .groups.meaning import MEANING_SETTINGS
from .groups.memory import MEMORY_SETTINGS
from .groups.notes import NOTES_SETTINGS
from .groups.privacy import PRIVACY_SETTINGS
from .groups.search import SEARCH_SETTINGS
from .groups.server import SERVER_SETTINGS
from .types import Setting, SettingError

SETTINGS_VERSION = 1
SETTINGS_FILE = "settings.toml"

GROUPS = (
    "Appearance",
    "Search",
    "Answers",
    "Notes and indexing",
    "Memory",
    "Privacy",
    "Server",
    "How meaning is compared",
)

SETTINGS: tuple[Setting, ...] = (
    *APPEARANCE_SETTINGS,
    *SEARCH_SETTINGS,
    *ANSWERS_SETTINGS,
    *NOTES_SETTINGS,
    *MEMORY_SETTINGS,
    *PRIVACY_SETTINGS,
    *SERVER_SETTINGS,
    *MEANING_SETTINGS,
)

BY_KEY = {setting.key: setting for setting in SETTINGS}
BY_FIELD = {setting.field: setting for setting in SETTINGS}
SECRET_KEYS = {setting.key for setting in SETTINGS if setting.secret}
RESTART_FIELDS = {setting.field for setting in SETTINGS if setting.restart}


def settings_file(home: Path) -> Path:
    return home / SETTINGS_FILE


def parse_value(setting: Setting, raw: Any) -> Any:
    """Convert a file, environment or form value, with a human error."""
    if setting.kind == "bool":
        if isinstance(raw, bool):
            return raw
        text = str(raw).strip().lower()
        if text in {"1", "on", "true", "yes", "enabled"}:
            return True
        if text in {"0", "off", "false", "no", "disabled", ""}:
            return False
        raise SettingError(f"{setting.label} must be on or off.")

    if setting.kind == "int":
        try:
            number = int(str(raw).strip())
        except (TypeError, ValueError):
            raise SettingError(
                f"{setting.label} must be a whole number."
            ) from None
        if setting.minimum is not None and number < setting.minimum:
            raise SettingError(
                f"{setting.label} must be at least {int(setting.minimum)}."
            )
        if setting.maximum is not None and number > setting.maximum:
            raise SettingError(
                f"{setting.label} must be at most {int(setting.maximum)}."
            )
        return number

    if setting.kind == "float":
        try:
            fraction = float(str(raw).strip())
        except (TypeError, ValueError):
            raise SettingError(f"{setting.label} must be a number.") from None
        if setting.minimum is not None and fraction < setting.minimum:
            raise SettingError(
                f"{setting.label} must be at least {setting.minimum:g}."
            )
        if setting.maximum is not None and fraction > setting.maximum:
            raise SettingError(
                f"{setting.label} must be at most {setting.maximum:g}."
            )
        return fraction

    if setting.kind == "nullable_float":
        text = "" if raw is None else str(raw).strip()
        if not text:
            return None
        return parse_value(replace(setting, kind="float"), text)

    if setting.kind == "time":
        text = str(raw).strip()
        try:
            hour, minute = (int(part) for part in text.split(":", 1))
        except (ValueError, TypeError):
            raise SettingError(
                f"{setting.label} must look like 08:00."
            ) from None
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise SettingError(f"{setting.label} must look like 08:00.")
        return f"{hour:02d}:{minute:02d}"

    if setting.kind == "choice":
        text = str(raw).strip().lower()
        if text not in setting.choices:
            options = ", ".join(setting.choices)
            raise SettingError(f"{setting.label} must be one of: {options}.")
        return text

    if setting.kind == "path":
        text = str(raw).strip()
        if not text:
            raise SettingError(f"{setting.label} cannot be empty.")
        return Path(text).expanduser().resolve()

    return "" if raw is None else str(raw)


def parse_document(text: str) -> dict[str, Any]:
    """Flatten and validate a settings file, returning technical key -> value."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SettingError(f"The settings file is not valid TOML: {exc}") from exc

    version = int(data.pop("schema_version", SETTINGS_VERSION))
    if version > SETTINGS_VERSION:
        raise SettingError(
            "This settings file was written by a newer version of engram."
        )

    flat: dict[str, Any] = {}
    for group, values in data.items():
        if isinstance(values, dict):
            for name, value in values.items():
                flat[f"{group}.{name}"] = value
        else:
            flat[str(group)] = values

    unknown = [key for key in flat if key not in BY_KEY]
    if unknown:
        raise SettingError(
            "Unknown setting: " + ", ".join(sorted(unknown)[:5])
        )
    return {key: parse_value(BY_KEY[key], value) for key, value in flat.items()}


def read_file(home: Path) -> tuple[dict[str, Any], int]:
    path = settings_file(home)
    if not path.is_file():
        return {}, SETTINGS_VERSION
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SettingError(f"Cannot read {path.name}: {exc}") from exc
    return parse_document(text), SETTINGS_VERSION


def resolve(home: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """Defaults < settings.toml < environment. Also returns the source."""
    stored, _ = read_file(home)
    values: dict[str, Any] = {}
    sources: dict[str, str] = {}

    for setting in SETTINGS:
        env_value = os.getenv(setting.env) if setting.env else None
        if env_value not in (None, ""):
            values[setting.field] = parse_value(setting, env_value)
            sources[setting.key] = "environment"
        elif setting.key in stored:
            values[setting.field] = parse_value(setting, stored[setting.key])
            sources[setting.key] = "file"
        else:
            values[setting.field] = setting.default_value(home)
            sources[setting.key] = "default"

    raw_rerank = os.getenv("ENGRAM_RERANK")
    if raw_rerank is not None:
        text = raw_rerank.strip().lower()
        if text in {"", "0", "off", "false", "no", "disabled"}:
            values["rerank"] = False
            values["rerank_backend"] = "off"
        elif text in {"1", "on", "true", "yes"}:
            values["rerank"] = True
            values["rerank_backend"] = "llm"
        else:
            values["rerank"] = True
            values["rerank_backend"] = text
        sources["search.smarter_ranking"] = "environment"
        sources["search.ranking_engine"] = "environment"

    return values, sources


def file_values(home: Path) -> dict[str, Any]:
    stored, _ = read_file(home)
    return {
        setting.key: parse_value(setting, stored[setting.key])
        for setting in SETTINGS
        if setting.key in stored
    }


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


def describe(home: Path, reveal: bool = False) -> list[dict[str, Any]]:
    values, sources = resolve(home)
    out: list[dict[str, Any]] = []
    for setting in SETTINGS:
        value = values[setting.field]
        if setting.secret:
            shown = value if reveal else ("set" if value else "")
            output_value: Any = shown
        elif isinstance(value, Path):
            output_value = str(value)
        else:
            output_value = value

        out.append(
            {
                "key": setting.key,
                "label": setting.label,
                "help": setting.help,
                "group": setting.group,
                "level": setting.level,
                "kind": setting.kind,
                "value": output_value,
                "default": (
                    str(setting.default_value(home))
                    if isinstance(setting.default_value(home), Path)
                    else setting.default_value(home)
                ),
                "choices": list(setting.choices),
                "minimum": setting.minimum,
                "maximum": setting.maximum,
                "unit": setting.unit,
                "restart": setting.restart,
                "secret": setting.secret,
                "is_set": bool(value) if setting.secret else True,
                "source": sources[setting.key],
                "locked": sources[setting.key] == "environment",
                "impact": setting.impact,
            }
        )
    return out
