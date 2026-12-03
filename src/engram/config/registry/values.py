"""Reading settings values: parsing, the file and the environment.

The catalog lives in ``registry.py``; this module turns raw file, environment
and form data into typed values, and resolves the effective settings.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import replace
from pathlib import Path
from typing import Any

from .registry import BY_KEY, SETTINGS, SETTINGS_FILE, SETTINGS_VERSION
from .types import Setting, SettingError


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
