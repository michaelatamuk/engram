"""Model-call audit shared by every provider."""

from __future__ import annotations

import hashlib
import time
from datetime import UTC, datetime

from ..config import Settings


def _record(
    cfg: Settings,
    purpose: str,
    model: str,
    prompt: str,
    started: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
) -> None:
    """Write an audit row. Never stores the prompt or note text."""
    try:
        from ..store import sqlite
        from ..store.sqlite.insights import usage as usage_store

        conn = sqlite.connect(cfg.db_path)
        try:
            usage_store.add_model_call(
                conn,
                datetime.now(UTC).isoformat(timespec="seconds"),
                model,
                purpose,
                hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                prompt_tokens,
                completion_tokens,
                int((time.perf_counter() - started) * 1000),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - auditing must not break an answer
        pass


__all__ = ["_record"]
