"""Describe, validate and change settings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .... import config
from ....config import Settings
from ....config import registry as settings
from ....core.errors import EngramError
from ....log import get
from ....store import sqlite
from ....store.sqlite import memory as memory_store
from ....store.sqlite import meta as meta_store
from ...clock import now

log = get("settings")


def settings_described(cfg: Settings, reveal: bool = False) -> dict:
    items = settings.describe(cfg.home, reveal=reveal)
    return {
        "settings": items,
        "groups": list(settings.GROUPS),
        "file": str(settings.settings_file(cfg.home)),
        "version": settings.SETTINGS_VERSION,
    }


def _settings_event(cfg: Settings, key: str, change: dict, surface: str) -> None:
    before = change.get("from")
    after = change.get("to")
    if isinstance(before, Path):
        before = str(before)
    if isinstance(after, Path):
        after = str(after)
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            memory_store.add_event(
                conn,
                now(),
                "settings.changed",
                key,
                json.dumps(
                    {"from": before, "to": after, "surface": surface},
                    ensure_ascii=False,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 - auditing must not block a save
        log.warning("could not write the settings event: %s", exc)


def update_settings(
    cfg: Settings, updates: dict[str, Any], surface: str = "web"
) -> dict:
    result = settings.write(cfg.home, updates, surface=surface)
    for key, change in result["changes"].items():
        _settings_event(cfg, key, change, surface)
    return result


def reset_setting(cfg: Settings, key: str, surface: str = "web") -> dict:
    entry = settings.BY_KEY.get(key)
    if entry is None:
        raise EngramError(f"unknown setting: {key}")
    current = config.load(home=cfg.home)
    before = getattr(current, entry.field)
    result = settings.remove(cfg.home, key)
    _settings_event(cfg, key, {"from": before, "to": None}, surface)
    return result


def export_settings(cfg: Settings) -> dict:
    """A portable file with effective values; secrets stay out of the export."""
    current = config.load(home=cfg.home)
    values: dict[str, Any] = {}
    for entry in settings.SETTINGS:
        if entry.secret:
            continue
        value = getattr(current, entry.field)
        values[entry.key] = str(value) if isinstance(value, Path) else value
    return {"text": settings.dump(cfg.home, values), "file": "engram-settings.toml"}


def import_settings(cfg: Settings, text: str, surface: str = "web") -> dict:
    document = settings.parse_document(text)
    settings.backup(cfg.home)
    result = settings.write(cfg.home, document, surface=surface)
    for key, change in result["changes"].items():
        _settings_event(cfg, key, change, surface)
    return result


def reset_all_settings(cfg: Settings, surface: str = "web") -> dict:
    saved = settings.backup(cfg.home)
    path = settings.settings_file(cfg.home)
    if path.is_file():
        path.unlink()
    _settings_event(
        cfg, "*", {"from": "settings.toml", "to": "defaults"}, surface
    )
    return {"reset": True, "backup": str(saved) if saved else None}


def settings_impact(cfg: Settings, keys: list[str]) -> list[dict]:
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            counts = dict(meta_store.counts(conn))
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - an estimate is optional
        counts = {"files": 0, "chunks": 0}

    out: list[dict] = []
    for key in keys:
        entry = settings.BY_KEY.get(key)
        if entry is None or not entry.impact:
            continue
        message = entry.impact.format(
            passages=counts.get("chunks", 0), notes=counts.get("files", 0)
        )
        if "{passages}" in entry.impact:
            seconds = max(1, round(counts.get("chunks", 0) * 0.03))
            unit = "second" if seconds == 1 else "seconds"
            message = f"{message} About {seconds} {unit}."
        out.append({"key": key, "label": entry.label, "message": message})
    return out
