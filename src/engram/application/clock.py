"""One clock for the use-case layer.

Timestamps are stored as UTC ISO-8601 strings truncated to seconds, which is
the format the index and front matter already use.
"""

from __future__ import annotations

from datetime import UTC, datetime


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
