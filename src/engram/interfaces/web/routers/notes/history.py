"""Revision history, revision restore and the trash."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from ..... import api
from ...contracts.notes import (
    HistoryResponse,
    NoteRestoreRequest,
    NoteWriteResponse,
    TrashResponse,
    TrashRestoreRequest,
    TrashRestoreResponse,
)
from ...security import cfg_of, fail

router = APIRouter()


def _trash_path(name: str) -> str:
    _, _, encoded = name.partition("__")
    return encoded.replace("__", "/")


@router.get(
    "/api/notes/history",
    response_model=HistoryResponse,
    openapi_extra={"summary": "Revision history"},
)
def notes_history(
    request: Request, path: str = Query(default="")
) -> HistoryResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        return HistoryResponse.model_validate(
            {"items": api.history(cfg, rel)}
        )
    except RuntimeError as exc:
        fail(404, str(exc))


@router.post(
    "/api/notes/restore",
    response_model=NoteWriteResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Restore a revision"},
)
def notes_restore(
    request: Request, payload: NoteRestoreRequest | None = None
) -> NoteWriteResponse:
    body = payload or NoteRestoreRequest()
    rel = body.path.strip()
    sha = body.sha.strip()
    if not rel or not sha:
        fail(400, "path and sha are required")
    cfg = cfg_of(request)
    try:
        return NoteWriteResponse.model_validate(
            api.restore_revision(cfg, rel, sha)
        )
    except RuntimeError as exc:
        fail(409, str(exc))


@router.get(
    "/api/trash",
    response_model=TrashResponse,
    openapi_extra={"summary": "List trashed notes"},
)
def trash_list(request: Request) -> TrashResponse:
    cfg = cfg_of(request)
    items = [
        {
            "name": name,
            "path": _trash_path(name),
            "deleted": name.partition("__")[0],
        }
        for name in api.trashed(cfg)
    ]
    return TrashResponse.model_validate({"items": items})


@router.post(
    "/api/trash/restore",
    response_model=TrashRestoreResponse,
    openapi_extra={"summary": "Restore a trashed note"},
)
def trash_restore(
    request: Request, payload: TrashRestoreRequest | None = None
) -> TrashRestoreResponse:
    body = payload or TrashRestoreRequest()
    name = body.name.strip()
    if not name:
        fail(400, "missing name")
    cfg = cfg_of(request)
    try:
        return TrashRestoreResponse.model_validate(api.undelete(cfg, name))
    except RuntimeError as exc:
        fail(404, str(exc))
