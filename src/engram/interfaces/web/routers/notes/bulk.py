"""Tag, bulk, undo and property mutations."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..... import api
from ...contracts.notes import (
    BulkResponse,
    NoteBulkRequest,
    NotePropertyRequest,
    NoteTagsRequest,
    NoteUndoRequest,
    PropertySetResponse,
    TagsSetResponse,
    UndoResponse,
)
from ...security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/notes/tags",
    response_model=TagsSetResponse,
    openapi_extra={"summary": "Set note tags"},
)
def notes_tags(
    request: Request, payload: NoteTagsRequest | None = None
) -> TagsSetResponse:
    body = payload or NoteTagsRequest()
    target = body.path.strip()
    if not target:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return TagsSetResponse.model_validate(
            api.set_tags(cfg, target, [str(tag) for tag in body.tags])
        )
    except RuntimeError as exc:
        fail(409, str(exc))


@router.post(
    "/api/notes/bulk",
    response_model=BulkResponse,
    openapi_extra={"summary": "Bulk note action"},
)
def notes_bulk(
    request: Request, payload: NoteBulkRequest | None = None
) -> BulkResponse:
    body = payload or NoteBulkRequest()
    cfg = cfg_of(request)
    try:
        return BulkResponse.model_validate(
            api.bulk_notes(
                cfg,
                body.action.strip(),
                [str(item) for item in body.paths],
                body.value,
            )
        )
    except RuntimeError as exc:
        fail(409, str(exc))


@router.post(
    "/api/notes/undo",
    response_model=UndoResponse,
    openapi_extra={"summary": "Undo a bulk action"},
)
def notes_undo(
    request: Request, payload: NoteUndoRequest | None = None
) -> UndoResponse:
    body = payload or NoteUndoRequest()
    token = body.undo.strip()
    if not token:
        fail(400, "missing undo token")
    cfg = cfg_of(request)
    try:
        return UndoResponse.model_validate(api.undo_bulk(cfg, token))
    except RuntimeError as exc:
        fail(409, str(exc))


@router.post(
    "/api/notes/property",
    response_model=PropertySetResponse,
    openapi_extra={"summary": "Set a property"},
)
def notes_property(
    request: Request, payload: NotePropertyRequest | None = None
) -> PropertySetResponse:
    body = payload or NotePropertyRequest()
    target = body.path.strip()
    name = body.name.strip()
    if not target or not name:
        fail(400, "path and name are required")
    cfg = cfg_of(request)
    try:
        return PropertySetResponse.model_validate(
            api.set_property(cfg, target, name, body.value)
        )
    except RuntimeError as exc:
        fail(409, str(exc))
