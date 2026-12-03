"""Shared process-wide writer lock."""

from __future__ import annotations

import threading

WRITE_LOCK = threading.RLock()
