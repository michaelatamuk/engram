"""Exports plus the model-backed ops: feedback, verification and extraction."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..deps import connection
from ..requests import ExtractRequest, FeedbackRequest, VerifyRequest
from ..schemas import (
    ExportTextResponse,
    ExtractResponse,
    FeedbackResponse,
    VerifyResponse,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/export/note",
    response_model=ExportTextResponse,
    openapi_extra={"summary": "Export one note"},
)
async def export_note(
    request: Request,
    path: str = Query(default=""),
    format: str = Query(default="md"),
) -> ExportTextResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return ExportTextResponse.model_validate(
            api.export_note(cfg, rel, as_html=format == "html")
        )
    except RuntimeError as exc:
        fail(404, str(exc))


@router.get(
    "/api/export/digest",
    response_model=ExportTextResponse,
    openapi_extra={"summary": "Export the digest"},
)
async def export_digest(request: Request) -> ExportTextResponse:
    cfg = cfg_of(request)
    return ExportTextResponse.model_validate(api.export_digest(cfg))


@router.post(
    "/api/feedback",
    response_model=FeedbackResponse,
    openapi_extra={"summary": "Record answer feedback"},
)
async def feedback(
    request: Request, payload: FeedbackRequest | None = None
) -> FeedbackResponse:
    body = payload or FeedbackRequest()
    question = body.q.strip()
    if not question:
        fail(400, "empty question")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        api.record_feedback(conn, question, bool(body.useful), body.sources)
    return FeedbackResponse(ok=True)


@router.post(
    "/api/verify",
    response_model=VerifyResponse,
    openapi_extra={"summary": "Verify an answer"},
)
async def verify(
    request: Request, payload: VerifyRequest | None = None
) -> VerifyResponse:
    body = payload or VerifyRequest()
    question = body.q.strip()
    answer = body.answer.strip()
    if not question or not answer:
        fail(400, "question and answer are required")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        hits = api.search(conn, cfg, question, k=6)
    try:
        return VerifyResponse.model_validate(api.verify_answer(cfg, answer, hits))
    except RuntimeError as exc:
        return VerifyResponse(unsupported=[], error=str(exc))


@router.post(
    "/api/extract",
    response_model=ExtractResponse,
    openapi_extra={"summary": "Extract a table"},
)
async def extract(
    request: Request, payload: ExtractRequest | None = None
) -> ExtractResponse:
    body = payload or ExtractRequest()
    paths = [str(item) for item in body.paths]
    columns = [
        str(item).strip() for item in body.columns if str(item).strip()
    ]
    if not paths or not columns:
        fail(400, "paths and columns are required")
    cfg = cfg_of(request)
    try:
        return ExtractResponse.model_validate(
            api.extract_table(cfg, paths[:10], columns[:6])
        )
    except RuntimeError as exc:
        return ExtractResponse(columns=columns, rows=[], error=str(exc))
