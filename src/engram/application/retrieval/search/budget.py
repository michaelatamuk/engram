"""Thread-local model-call budget for one query."""

from __future__ import annotations

import threading

from ....config import Settings

_MODEL_STATE = threading.local()


def start_model_query(cfg: Settings) -> None:
    _MODEL_STATE.used = 0
    _MODEL_STATE.limit = cfg.model_calls_per_query


def take_model_call() -> bool:
    used = int(getattr(_MODEL_STATE, "used", 0))
    limit = int(getattr(_MODEL_STATE, "limit", 3))
    if used >= limit:
        return False
    _MODEL_STATE.used = used + 1
    return True


_start_model_query = start_model_query
_take_model_call = take_model_call
