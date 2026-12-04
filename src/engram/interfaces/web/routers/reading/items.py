"""Saved reading items and their status."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..... import api
from ...contracts.reading import (
    FeedRefreshRequest,
    FeedRefreshResponse,
    ReadingResponse,
    ReadingSaveRequest,
    ReadingSaveResponse,
    ReadingStatusRequest,
    ReadingStatusResponse,
)
from ...deps import connection
from ...security import cfg_of, fail

router = APIRouter()


@router.get("/api/reading", response_model=ReadingResponse)
def reading_get(request: Request) -> ReadingResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return ReadingResponse.model_validate(
            {"items": api.reading_items(conn, cfg)}
        )


@router.post(
    "/api/reading",
    response_model=ReadingSaveResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Save a reading item"},
)
def reading_post(
    request: Request, payload: ReadingSaveRequest | None = None
) -> dict:
    body = payload or ReadingSaveRequest()
    url = body.url.strip()
    if not url:
        fail(400, "missing url")
    cfg = cfg_of(request)
    try:
        return api.save_reading(cfg, url, body.author)
    except RuntimeError as exc:
        return {"error": str(exc)}


@router.post(
    "/api/feeds/refresh",
    response_model=FeedRefreshResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Fetch unseen entries from a feed"},
)
def feed_refresh(
    request: Request, payload: FeedRefreshRequest | None = None
) -> dict:
    body = payload or FeedRefreshRequest()
    url = body.url.strip()
    if not url:
        fail(400, "missing feed URL")
    try:
        return api.refresh_feed(cfg_of(request), url, body.limit)
    except RuntimeError as exc:
        fail(400, str(exc))


@router.post(
    "/api/reading/status",
    response_model=ReadingStatusResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Set reading status"},
)
def reading_status(
    request: Request, payload: ReadingStatusRequest | None = None
) -> dict:
    body = payload or ReadingStatusRequest()
    target = body.path.strip()
    if not target:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return api.set_reading_status(cfg, target, body.status.strip())
    except RuntimeError as exc:
        fail(409, str(exc))
