"""Capture a URL into the vault."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..... import api
from ...contracts.notes import CaptureUrlRequest, CaptureUrlResponse
from ...security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/capture/url",
    response_model=CaptureUrlResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Capture a URL"},
)
def capture_url(
    request: Request, payload: CaptureUrlRequest | None = None
) -> dict:
    body = payload or CaptureUrlRequest()
    target = body.url.strip()
    if not target:
        fail(400, "missing url")
    tags = tuple(
        str(tag).strip().lower() for tag in body.tags if str(tag).strip()
    )
    cfg = cfg_of(request)
    try:
        return api.capture_url(cfg, target, tags)
    except RuntimeError as exc:
        return {"error": str(exc)}
