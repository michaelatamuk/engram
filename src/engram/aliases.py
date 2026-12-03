"""Alias map: codenames, abbreviations and typos -> canonical search terms.

Loaded from `config/aliases.toml` and cached until the file changes.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

_CACHE: dict[tuple[str, float], dict[str, tuple[str, ...]]] = {}


def _read(path: Path) -> dict[str, tuple[str, ...]]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}

    raw = data.get("aliases", {})
    if not isinstance(raw, dict):
        return {}

    mapping: dict[str, tuple[str, ...]] = {}
    for key, value in raw.items():
        values = value if isinstance(value, list) else [value]
        mapping[str(key).strip().lower()] = tuple(
            str(item).strip().lower() for item in values if str(item).strip()
        )
    return mapping


def load(path: Path | str) -> dict[str, tuple[str, ...]]:
    path = Path(path)
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {}

    key = (str(path), stamp)
    if key not in _CACHE:
        _CACHE.clear()
        _CACHE[key] = _read(path)
    return _CACHE[key]
