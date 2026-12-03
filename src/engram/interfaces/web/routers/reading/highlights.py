"""Highlights, annotation aliases, PDF pages and highlight exports."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from ..... import api
from ...contracts.reading import (
    ExportHighlightResponse,
    HighlightCreateRequest,
    HighlightCreateResponse,
    HighlightDeleteRequest,
    HighlightDeleteResponse,
    HighlightNoteRequest,
    HighlightNoteResponse,
    HighlightsResponse,
    PdfResponse,
)
from ...deps import connection
from ...security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/highlights",
    response_model=HighlightsResponse,
    openapi_extra={
        "summary": "List highlights",
        "description": (
            "With no path, returns every highlight (optionally filtered by q). "
            "With ?path=, returns the highlights anchored in that note."
        ),
    },
)
def highlights_get(
    request: Request,
    path: str = Query(default=""),
    q: str = Query(default=""),
) -> HighlightsResponse:
    cfg = cfg_of(request)
    rel = path.strip()
    with connection(cfg) as conn:
        items = (
            api.list_highlights(conn, rel)
            if rel
            else api.highlight_all(conn, q)
        )
    return HighlightsResponse.model_validate({"items": items})


@router.post(
    "/api/highlights",
    response_model=HighlightCreateResponse,
    openapi_extra={"summary": "Add a highlight"},
)
def highlights_create(
    request: Request, payload: HighlightCreateRequest | None = None
) -> HighlightCreateResponse:
    body = payload or HighlightCreateRequest()
    target = body.path.strip()
    quote = body.quote.strip()
    if not target or not quote:
        fail(400, "path and quote are required")
    cfg = cfg_of(request)
    try:
        return HighlightCreateResponse.model_validate(
            api.add_highlight(
                cfg,
                target,
                quote,
                body.comment,
                body.start,
                body.end,
                color=body.color or "amber",
                page=body.page,
                rects=body.rects,
            )
        )
    except RuntimeError as exc:
        fail(409, str(exc))


@router.post(
    "/api/highlights/delete",
    response_model=HighlightDeleteResponse,
    openapi_extra={"summary": "Remove a highlight"},
)
def highlights_delete(
    request: Request, payload: HighlightDeleteRequest | None = None
) -> HighlightDeleteResponse:
    body = payload or HighlightDeleteRequest()
    cfg = cfg_of(request)
    try:
        return HighlightDeleteResponse.model_validate(
            api.remove_highlight(cfg, int(body.id or 0))
        )
    except (RuntimeError, TypeError, ValueError) as exc:
        fail(404, str(exc))


# Deprecated HTTP aliases. The released v0.1.1 UI calls these paths; they must
# behave exactly like the canonical /api/highlights routes.
@router.get(
    "/api/annotations",
    response_model=HighlightsResponse,
    deprecated=True,
    openapi_extra={"summary": "List highlights (deprecated /api/annotations alias)"},
)
def annotations_get(
    request: Request,
    path: str = Query(default=""),
    q: str = Query(default=""),
) -> HighlightsResponse:
    return highlights_get(request, path=path, q=q)


@router.post(
    "/api/annotations",
    response_model=HighlightCreateResponse,
    deprecated=True,
    openapi_extra={"summary": "Add a highlight (deprecated /api/annotations alias)"},
)
def annotations_create(
    request: Request, payload: HighlightCreateRequest | None = None
) -> HighlightCreateResponse:
    return highlights_create(request, payload=payload)


@router.post(
    "/api/annotations/delete",
    response_model=HighlightDeleteResponse,
    deprecated=True,
    openapi_extra={
        "summary": "Remove a highlight (deprecated /api/annotations/delete alias)"
    },
)
def annotations_delete(
    request: Request, payload: HighlightDeleteRequest | None = None
) -> HighlightDeleteResponse:
    return highlights_delete(request, payload=payload)


@router.get(
    "/api/highlights/export",
    response_model=ExportHighlightResponse,
    openapi_extra={"summary": "Export highlight"},
)
def highlights_export(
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
def highlights_note(
    request: Request, payload: HighlightNoteRequest | None = None
) -> dict:
    body = payload or HighlightNoteRequest()
    cfg = cfg_of(request)
    try:
        return api.highlight_to_note(cfg, int(body.id or 0))
    except (RuntimeError, ValueError) as exc:
        fail(409, str(exc))


@router.get("/api/pdf", response_model=PdfResponse, openapi_extra={"summary": "PDF passages"})
def pdf(request: Request, path: str = Query(default="")) -> PdfResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return PdfResponse.model_validate(api.pdf_pages(cfg, rel))
    except RuntimeError as exc:
        fail(400, str(exc))
