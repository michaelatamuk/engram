"""Settings, health, connection tests and model usage."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import config
from .. import settings_registry as settings
from ..config import Settings
from ..core.errors import EngramError
from ..log import get
from ..store import sqlite

log = get("settings")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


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
            sqlite.add_event(
                conn,
                _now(),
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
            counts = dict(sqlite.counts(conn))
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


def test_connection(cfg: Settings, service: str) -> dict:
    """A 3-second probe. Never returns or logs the key."""
    if service == "answers":
        base = cfg.llm_base_url
        key = cfg.llm_api_key
    elif service == "meaning":
        base = cfg.embed_base_url
        key = cfg.embed_api_key
    else:
        raise EngramError(f"unknown service: {service}")

    request = urllib.request.Request(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"} if key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            if 200 <= response.status < 300:
                return {"ok": True, "message": "The service answered."}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {
                "ok": False,
                "message": "The service answered but refused the key.",
            }
        return {"ok": False, "message": f"The service answered with {exc.code}."}
    except Exception:  # noqa: BLE001 - the message is the product
        return {
            "ok": False,
            "message": f"Could not reach the service at {base}. Check the address.",
        }
    return {"ok": False, "message": "The service did not answer."}


def health(conn, cfg: Settings) -> dict:
    counts = dict(sqlite.counts(conn))
    rows = conn.execute("SELECT MAX(mtime) AS latest FROM files").fetchone()
    latest = rows["latest"] if rows else None
    changed = (
        datetime.fromtimestamp(latest, UTC).isoformat(timespec="seconds")
        if latest
        else ""
    )
    events = sqlite.recent_events(conn, 1)
    last_event = dict(events[0]) if events else None
    local = any(
        host in cfg.llm_base_url
        for host in ("localhost", "127.0.0.1", "0.0.0.0", "::1")
    )
    return {
        "files": counts.get("files", 0),
        "passages": counts.get("chunks", 0),
        "last_changed": changed,
        "answer_model": cfg.llm_model,
        "answer_local": local,
        "last_event": last_event,
        "settings_file": str(settings.settings_file(cfg.home)),
        "sentence": (
            f"{counts.get('chunks', 0)} passages from "
            f"{counts.get('files', 0)} notes. Last change {changed or 'never'}. "
            f"Answers use a {'local' if local else 'remote'} model."
        ),
    }


def model_usage(conn, days: int = 30) -> dict:
    rows = sqlite.usage_by_day(conn, days)
    totals = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    items: list[dict] = []
    for row in rows:
        item = dict(row)
        items.append(item)
        totals["calls"] += int(item["calls"] or 0)
        totals["prompt_tokens"] += int(item["prompt_tokens"] or 0)
        totals["completion_tokens"] += int(item["completion_tokens"] or 0)
    return {"items": items, "totals": totals, "days": days}


