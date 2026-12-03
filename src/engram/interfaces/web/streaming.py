"""NDJSON answer streaming with a small concurrency cap."""

from __future__ import annotations

import json
import threading
from collections.abc import AsyncIterator
from contextlib import closing

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import iterate_in_threadpool

from ... import api
from ...store import sqlite
from .contracts.search import AskRequest
from .security import cfg_of, fail, secure

# Answer streams are cheap to start and expensive to hold; cap them.
STREAMS = threading.BoundedSemaphore(4)

router = APIRouter()


def _events(request: Request, body: AskRequest) -> Response:
    question = body.q.strip()
    if not question:
        fail(400, "empty question")
    if not STREAMS.acquire(blocking=False):
        fail(429, "too many answers at once")

    cfg = cfg_of(request)

    def events_sync():
        with closing(sqlite.connect(cfg.db_path)) as conn:
            for event in api.answer_stream(
                conn, cfg, question, history=body.history
            ):
                yield (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")

    async def events() -> AsyncIterator[bytes]:
        iterator = events_sync()
        try:
            async for chunk in iterate_in_threadpool(iterator):
                yield chunk
        except (BrokenPipeError, TimeoutError, ConnectionError):
            pass
        finally:
            iterator.close()
            STREAMS.release()

    return secure(
        StreamingResponse(
            events(),
            media_type="application/x-ndjson; charset=utf-8",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    )


@router.post("/api/ask/stream", openapi_extra={"summary": "Stream an answer"})
async def ask_stream(request: Request, payload: AskRequest | None = None) -> Response:
    return _events(request, payload or AskRequest())


__all__ = ["STREAMS", "router"]
