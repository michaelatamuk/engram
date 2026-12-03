"""Notes, annotations, links and typed properties."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from fastapi import APIRouter, Query, Request

from .... import api
from ....parse import frontmatter
from ..deps import connection
from ..requests import (
    AnnotationCreateRequest,
    AnnotationDeleteRequest,
    CaptureUrlRequest,
    NoteBulkRequest,
    NoteDeleteRequest,
    NotePropertyRequest,
    NoteRenameRequest,
    NoteTagsRequest,
    NoteUndoRequest,
    NoteWriteRequest,
    SchemaSaveRequest,
)
from ..schemas import (
    AnnotationCreateResponse,
    AnnotationDeleteResponse,
    AnnotationsResponse,
    BulkResponse,
    CaptureUrlResponse,
    DeleteResponse,
    LinksResponse,
    NotePropertiesResponse,
    NoteResponse,
    NotesListResponse,
    NoteWriteResponse,
    PropertySetResponse,
    RenameResponse,
    SchemaResponse,
    SchemaSaveResponse,
    TagsSetResponse,
    UndoResponse,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get("/api/note", response_model=NoteResponse)
async def note(request: Request, path: str = Query(default="")) -> NoteResponse:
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
async def links(request: Request, path: str = Query(default="")) -> LinksResponse:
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
async def notes_list(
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
async def properties(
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


@router.get(
    "/api/schema",
    response_model=SchemaResponse,
    openapi_extra={"summary": "Property schema"},
)
async def schema_get(request: Request) -> SchemaResponse:
    cfg = cfg_of(request)
    return SchemaResponse.model_validate({"properties": api.property_schema(cfg)})


@router.post(
    "/api/schema",
    response_model=SchemaSaveResponse,
    openapi_extra={"summary": "Save the property schema"},
)
async def schema_post(
    request: Request, payload: SchemaSaveRequest | None = None
) -> SchemaSaveResponse:
    body = payload or SchemaSaveRequest()
    items = body.properties
    if not isinstance(items, list):
        fail(400, "properties must be a list")
    cfg = cfg_of(request)
    try:
        return SchemaSaveResponse.model_validate(api.save_property_schema(cfg, items))
    except RuntimeError as exc:
        fail(409, str(exc))


@router.get(
    "/api/annotations",
    response_model=AnnotationsResponse,
    openapi_extra={"summary": "Annotations"},
)
async def annotations_get(
    request: Request, path: str = Query(default="")
) -> AnnotationsResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return AnnotationsResponse.model_validate(
            {"items": api.list_annotations(conn, rel)}
        )


@router.post(
    "/api/annotations",
    response_model=AnnotationCreateResponse,
    openapi_extra={"summary": "Add an annotation"},
)
async def annotations_create(
    request: Request, payload: AnnotationCreateRequest | None = None
) -> AnnotationCreateResponse:
    body = payload or AnnotationCreateRequest()
    target = body.path.strip()
    quote = body.quote.strip()
    if not target or not quote:
        fail(400, "path and quote are required")
    cfg = cfg_of(request)
    try:
        return AnnotationCreateResponse.model_validate(
            api.annotate(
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
    "/api/annotations/delete",
    response_model=AnnotationDeleteResponse,
    openapi_extra={"summary": "Remove an annotation"},
)
async def annotations_delete(
    request: Request, payload: AnnotationDeleteRequest | None = None
) -> AnnotationDeleteResponse:
    body = payload or AnnotationDeleteRequest()
    cfg = cfg_of(request)
    try:
        return AnnotationDeleteResponse.model_validate(
            api.remove_annotation(cfg, int(body.id or 0))
        )
    except (RuntimeError, TypeError, ValueError) as exc:
        fail(404, str(exc))


@router.post(
    "/api/notes",
    response_model=NoteWriteResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Create or edit a note"},
)
async def notes_create(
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
async def notes_rename(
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
async def notes_delete(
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


@router.post(
    "/api/notes/tags",
    response_model=TagsSetResponse,
    openapi_extra={"summary": "Set note tags"},
)
async def notes_tags(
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
async def notes_bulk(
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
async def notes_undo(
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
async def notes_property(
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


@router.post(
    "/api/capture/url",
    response_model=CaptureUrlResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Capture a URL"},
)
async def capture_url(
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
