"""SQLite persistence: the connection lifecycle for the table modules."""

from __future__ import annotations

from .connection import connect, writing

__all__ = ["connect", "writing"]
