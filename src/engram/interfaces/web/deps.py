"""Small shared helpers for the routers: settings and a database connection."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from ...config import Settings
from ...store import sqlite


@contextmanager
def connection(cfg: Settings) -> Iterator[sqlite3.Connection]:
    conn = sqlite.connect(cfg.db_path)
    try:
        yield conn
    finally:
        conn.close()


__all__ = ["connection"]
