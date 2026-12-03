"""Daily notes and their templates."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.daily import (
    DailyRequest,
    DailyResponse,
    TemplateResponse,
    TemplateSaveRequest,
    TemplatesResponse,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/templates",
    response_model=TemplatesResponse,
    openapi_extra={"summary": "Note templates"},
)
def templates(request: Request) -> TemplatesResponse:
    cfg = cfg_of(request)
    return TemplatesResponse.model_validate({"items": api.templates(cfg)})


@router.get(
    "/api/templates/content",
    response_model=TemplateResponse,
    openapi_extra={"summary": "Read one template"},
)
def template(
    request: Request, name: str = Query(default="daily")
) -> TemplateResponse:
    cfg = cfg_of(request)
    try:
        return TemplateResponse(
            name=name.strip().lower(),
            content=api.template_content(cfg, name),
        )
    except RuntimeError as exc:
        fail(404, str(exc))


@router.post(
    "/api/templates",
    response_model=TemplateResponse,
    openapi_extra={"summary": "Save a template"},
)
def save_template(
    request: Request, payload: TemplateSaveRequest | None = None
) -> TemplateResponse:
    body = payload or TemplateSaveRequest()
    cfg = cfg_of(request)
    try:
        saved = api.save_template(cfg, body.name, body.content)
        return TemplateResponse(
            name=saved["name"],
            content=api.template_content(cfg, saved["name"]),
        )
    except RuntimeError as exc:
        fail(400, str(exc))


@router.post(
    "/api/daily",
    response_model=DailyResponse,
    openapi_extra={"summary": "Open or create a daily note"},
)
def daily(
    request: Request, payload: DailyRequest | None = None
) -> DailyResponse:
    body = payload or DailyRequest()
    cfg = cfg_of(request)
    try:
        return DailyResponse.model_validate(
            api.daily_note(cfg, body.date, body.template)
        )
    except RuntimeError as exc:
        fail(400, str(exc))
