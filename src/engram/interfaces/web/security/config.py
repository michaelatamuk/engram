"""Live configuration: read-through state and reload on file mtime."""

from __future__ import annotations

from dataclasses import replace

from fastapi import FastAPI, Request

from ....config import Settings
from ....config import load as load_config
from ....settings_registry import RESTART_FIELDS, settings_file


def settings_mtime(home) -> float:
    path = settings_file(home)
    try:
        return path.stat().st_mtime if path.is_file() else 0.0
    except OSError:
        return 0.0


def reload_cfg(app: FastAPI) -> Settings:
    """Reload when the file changed; keep startup-only values frozen."""
    state = app.state
    cfg = state.cfg
    path = settings_file(cfg.home)
    try:
        mtime = path.stat().st_mtime if path.is_file() else 0.0
    except OSError:
        return cfg
    if mtime == state.settings_mtime:
        return cfg

    try:
        fresh = load_config(home=cfg.home)
    except Exception:  # noqa: BLE001 - a broken file must not drop the server
        return cfg

    state.cfg = replace(
        fresh,
        **{field: getattr(cfg, field) for field in RESTART_FIELDS},
    )
    state.settings_mtime = mtime
    return state.cfg


def cfg_of(request: Request) -> Settings:
    return getattr(request.state, "cfg", request.app.state.cfg)
