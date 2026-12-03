"""Create, rename and delete notes."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..... import api
from ...contracts.notes import (
    DeleteResponse,
    NoteDeleteRequest,
    NoteRenameRequest,
    NoteWriteRequest,
    NoteWriteResponse,
    RenameResponse,
)
from ...security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/notes",
    response_model=NoteWriteResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Create or edit a note"},
)
def notes_create(
    request: Request, payload: NoteWriteRequest | None = None
) -> dict:
    body = payload or NoteWriteRequest()
    content = body.content.strip()
    if not content:
        fail(400, "empty content")
    cfg = cfg_of(request)
    if body.path:
        try:
            return api.write_note(cfg, body.path, content, body.expected_sha)
        except RuntimeError as exc:
            fail(409, str(exc))
    return api.add_capture(
        cfg,
        content,
        source="answer",
        tags=tuple(body.tags or ()),
    )


@router.post(
    "/api/notes/rename",
    response_model=RenameResponse,
    openapi_extra={"summary": "Rename a note"},
)
def notes_rename(
    request: Request, payload: NoteRenameRequest | None = None
) -> RenameResponse:
    body = payload or NoteRenameRequest.model_validate({})
    old = body.from_.strip()
    new = body.to.strip()
    if not old or not new:
        fail(400, "from and to are required")
    cfg = cfg_of(request)
    try:
        return RenameResponse.model_validate(api.rename_note(cfg, old, new))
    except RuntimeError as exc:
        fail(409, str(exc))


@router.post(
    "/api/notes/delete",
    response_model=DeleteResponse,
    openapi_extra={"summary": "Delete a note"},
)
def notes_delete(
    request: Request, payload: NoteDeleteRequest | None = None
) -> DeleteResponse:
    body = payload or NoteDeleteRequest()
    target = body.path.strip()
    if not target:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return DeleteResponse.model_validate(api.delete_note(cfg, target))
    except RuntimeError as exc:
        fail(404, str(exc))
