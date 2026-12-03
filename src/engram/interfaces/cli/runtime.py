"""Process-level glue shared by the CLI entry point and its commands."""

from __future__ import annotations

import sys

from ...store import sqlite


def _reconfigure_streams() -> None:
    """Windows consoles default to a legacy code page; never crash on output."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _connect(cfg):
    return sqlite.connect(cfg.db_path)


__all__ = ["_connect", "_reconfigure_streams"]
