"""Read notes, backlinks and typed properties."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from fastapi import APIRouter, Query, Request

from ..... import api
from .....parse import frontmatter
from ...contracts.notes import (
    LinksResponse,
    NotePropertiesResponse,
    NoteResponse,
    NotesListResponse,
)
from ...deps import connection
from ...security import cfg_of, fail

router = APIRouter()


@router.get("/api/note", response_model=NoteResponse)
def note(request: Request, path: str = Query(default="")) -> NoteResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    try:
        target = api.resolve_note(cfg, rel)
    except RuntimeError as exc:
        fail(400, str(exc))
    if not target.is_file():
        fail(404, "not found")
    try:
        data = target.read_bytes()
    except OSError:
        fail(500, "cannot read the note")
    raw = data.decode("utf-8", errors="replace")
    meta, body = frontmatter.split(raw)
    return NoteResponse(
        path=rel,
        text=body[:200_000],
        raw=raw[:200_000],
        sha=hashlib.sha256(data).hexdigest(),
        modified=datetime.fromtimestamp(target.stat().st_mtime, UTC).isoformat(
            timespec="seconds"
        ),
        tags=list(frontmatter.tags_of(meta)),
        title=str(meta.get("title") or ""),
        url=str(meta.get("url") or ""),
        author=str(meta.get("author") or ""),
        status=str(meta.get("status") or ""),
    )


@router.get("/api/links", response_model=LinksResponse)
def links(request: Request, path: str = Query(default="")) -> LinksResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return LinksResponse.model_validate(
            {
                "backlinks": api.backlinks(conn, rel),
                "outgoing": api.outgoing(conn, rel),
            }
        )


@router.get(
    "/api/notes/list",
    response_model=NotesListResponse,
    openapi_extra={"summary": "List notes"},
)
def notes_list(
    request: Request,
    where: str = Query(default=""),
    sort: str = Query(default="path"),
) -> NotesListResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return NotesListResponse.model_validate(
            api.note_list(conn, cfg, api.parse_property_filters(where), sort)
        )


@router.get(
    "/api/properties",
    response_model=NotePropertiesResponse,
    openapi_extra={"summary": "Note properties"},
)
def properties(
    request: Request, path: str = Query(default="")
) -> NotePropertiesResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return NotePropertiesResponse.model_validate(
            api.properties_of(conn, cfg, rel)
        )
