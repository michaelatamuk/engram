"""Saved reading, highlights, PDF pages and spaced reviews."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..deps import connection
from ..requests import (
    HighlightNoteRequest,
    ReadingSaveRequest,
    ReadingStatusRequest,
    ReviewAddRequest,
    ReviewAnswerRequest,
)
from ..schemas import (
    ExportHighlightResponse,
    HighlightNoteResponse,
    HighlightsResponse,
    PdfResponse,
    ReadingResponse,
    ReadingSaveResponse,
    ReadingStatusResponse,
    ReviewAddResponse,
    ReviewAnswerResponse,
    ReviewsResponse,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get("/api/reading", response_model=ReadingResponse)
async def reading_get(request: Request) -> ReadingResponse:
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
async def reading_post(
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
    "/api/reading/status",
    response_model=ReadingStatusResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Set reading status"},
)
async def reading_status(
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


@router.get("/api/highlights", response_model=HighlightsResponse)
async def highlights_get(
    request: Request, q: str = Query(default="")
) -> HighlightsResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return HighlightsResponse.model_validate(
            {"items": api.highlight_all(conn, q)}
        )


@router.get(
    "/api/highlights/export",
    response_model=ExportHighlightResponse,
    openapi_extra={"summary": "Export highlight"},
)
async def highlights_export(
    request: Request, id: int = Query(default=0)
) -> ExportHighlightResponse:
    cfg = cfg_of(request)
    try:
        return ExportHighlightResponse.model_validate(
            api.export_highlight(cfg, int(id or 0))
        )
    except (RuntimeError, ValueError) as exc:
        fail(404, str(exc))


@router.post(
    "/api/highlights/note",
    response_model=HighlightNoteResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Highlight to note"},
)
async def highlights_note(
    request: Request, payload: HighlightNoteRequest | None = None
) -> dict:
    body = payload or HighlightNoteRequest()
    cfg = cfg_of(request)
    try:
        return api.highlight_to_note(cfg, int(body.id or 0))
    except (RuntimeError, ValueError) as exc:
        fail(409, str(exc))


@router.get("/api/pdf", response_model=PdfResponse, openapi_extra={"summary": "PDF passages"})
async def pdf(request: Request, path: str = Query(default="")) -> PdfResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return PdfResponse.model_validate(api.pdf_pages(cfg, rel))
    except RuntimeError as exc:
        fail(400, str(exc))


@router.get("/api/reviews/due", response_model=ReviewsResponse)
async def reviews_due(
    request: Request, limit: int = Query(default=20)
) -> ReviewsResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return ReviewsResponse.model_validate(
            {"items": api.due_reviews(conn, limit=int(limit or 20))}
        )


@router.post(
    "/api/reviews",
    response_model=ReviewAddResponse,
    openapi_extra={"summary": "Add a review card"},
)
async def reviews_add(
    request: Request, payload: ReviewAddRequest | None = None
) -> ReviewAddResponse:
    body = payload or ReviewAddRequest()
    cfg = cfg_of(request)
    try:
        return ReviewAddResponse.model_validate(
            api.add_review(cfg, int(body.annotation_id or 0))
        )
    except (RuntimeError, ValueError) as exc:
        fail(409, str(exc))


@router.post(
    "/api/reviews/answer",
    response_model=ReviewAnswerResponse,
    openapi_extra={"summary": "Answer a review card"},
)
async def reviews_answer(
    request: Request, payload: ReviewAnswerRequest | None = None
) -> ReviewAnswerResponse:
    body = payload or ReviewAnswerRequest()
    cfg = cfg_of(request)
    try:
        return ReviewAnswerResponse.model_validate(
            api.answer_review(cfg, int(body.id or 0), body.result)
        )
    except (RuntimeError, ValueError) as exc:
        fail(409, str(exc))
