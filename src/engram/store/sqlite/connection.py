"""Connection, writer lock and transaction helper."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .locks import WRITE_LOCK
from .migrations import ensure_schema

_WRITE_KEYWORDS = frozenset(
    {
        "ALTER",
        "ANALYZE",
        "ATTACH",
        "BEGIN",
        "COMMIT",
        "CREATE",
        "DELETE",
        "DETACH",
        "DROP",
        "END",
        "INSERT",
        "REINDEX",
        "RELEASE",
        "REPLACE",
        "ROLLBACK",
        "SAVEPOINT",
        "UPDATE",
        "VACUUM",
    }
)


def _leading_keyword(sql: str) -> str:
    text = sql
    while True:
        text = text.lstrip()
        if text.startswith("--"):
            newline = text.find("\n")
            text = "" if newline < 0 else text[newline + 1 :]
            continue
        if text.startswith("/*"):
            end = text.find("*/")
            text = "" if end < 0 else text[end + 2 :]
            continue
        break
    match = re.match(r"[A-Za-z_]+", text)
    return match.group(0).upper() if match else ""


def _is_mutation(sql: str) -> bool:
    return _leading_keyword(sql) in _WRITE_KEYWORDS


class _Connection(sqlite3.Connection):
    """A connection that holds the process-wide writer lock while mutating.

    Reads never take the lock, so they stay concurrent. Writes take it on the
    first mutating statement and give it back on commit, rollback or close,
    which makes an implicit transaction span exactly the locked window.
    """

    _holds_write_lock = False

    def _start_write(self) -> None:
        if not self._holds_write_lock:
            WRITE_LOCK.acquire()
            self._holds_write_lock = True

    def _finish_write(self) -> None:
        if self._holds_write_lock:
            self._holds_write_lock = False
            WRITE_LOCK.release()

    def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
        mutating = _is_mutation(sql)
        if mutating:
            self._start_write()
        try:
            cursor = super().execute(sql, parameters)
        except BaseException:
            if mutating and not self.in_transaction:
                self._finish_write()
            raise
        if mutating and not self.in_transaction:
            self._finish_write()
        return cursor

    def executemany(self, sql: str, parameters: Any, /) -> sqlite3.Cursor:
        mutating = _is_mutation(sql)
        if mutating:
            self._start_write()
        try:
            cursor = super().executemany(sql, parameters)
        except BaseException:
            if mutating and not self.in_transaction:
                self._finish_write()
            raise
        if mutating and not self.in_transaction:
            self._finish_write()
        return cursor

    def executescript(self, sql_script: str, /) -> sqlite3.Cursor:
        self._start_write()
        try:
            cursor = super().executescript(sql_script)
        except BaseException:
            if not self.in_transaction:
                self._finish_write()
            raise
        if not self.in_transaction:
            self._finish_write()
        return cursor

    def commit(self) -> None:
        try:
            super().commit()
        finally:
            if not self.in_transaction:
                self._finish_write()

    def rollback(self) -> None:
        try:
            super().rollback()
        finally:
            if not self.in_transaction:
                self._finish_write()

    def close(self) -> None:
        try:
            super().close()
        finally:
            self._finish_write()


@contextmanager
def writing(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run one write transaction under the process-wide writer queue.

    Use this when several statements must commit together. Plain single
    statements are already serialised by :class:`_Connection`.
    """
    with WRITE_LOCK:
        own_transaction = not conn.in_transaction
        if own_transaction:
            conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            if own_transaction:
                conn.commit()
        except BaseException:
            if own_transaction:
                conn.rollback()
            raise


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, factory=_Connection)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=NORMAL")
        # Switching journal mode needs a moment of exclusivity. Serialise the
        # switch in-process and leave already-WAL databases alone.
        mode = conn.execute("PRAGMA journal_mode").fetchone()
        if mode is None or str(mode[0]).lower() != "wal":
            with WRITE_LOCK:
                conn.execute("PRAGMA journal_mode=WAL")
    except BaseException:
        conn.close()
        raise
    return conn


def connect(db_path: Path) -> sqlite3.Connection:
    conn = _connect(db_path)
    try:
        ensure_schema(conn)
    except Exception:
        conn.close()
        raise
    return conn
