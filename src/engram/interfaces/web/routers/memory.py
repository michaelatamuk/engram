"""Entity memory reads and rebuild."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.memory import (
    ConfirmRequest,
    DuplicatesResponse,
    EntitiesResponse,
    Fact,
    ForgetRequest,
    ForgetResponse,
    MemoryExport,
    MemoryImportRequest,
    MemoryImportResult,
    MemoryRebuildResponse,
    MemoryRecord,
    MergeRequest,
    MergeResponse,
    RecallResponse,
    RememberRequest,
    RememberResponse,
    WhyResponse,
)
from ..deps import connection
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/entities",
    response_model=EntitiesResponse,
    openapi_extra={"summary": "Entities the base remembers"},
)
def entities(
    request: Request, limit: int = Query(default=50)
) -> EntitiesResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return EntitiesResponse.model_validate(
            {"items": api.entities(conn, cfg, limit=min(max(limit, 1), 200))}
        )


@router.get(
    "/api/memory",
    response_model=MemoryRecord,
    openapi_extra={"summary": "What the base remembers about an entity"},
)
def memory(request: Request, entity: str = Query(default="")) -> MemoryRecord:
    name = entity.strip()
    if not name:
        fail(400, "missing entity")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        record = api.memory(conn, cfg, name)
    if record is None:
        fail(404, f"nothing remembered about {name!r}")
    return MemoryRecord.model_validate(record)


@router.post(
    "/api/memory/remember",
    response_model=RememberResponse,
    openapi_extra={"summary": "Remember a personal fact"},
)
def remember(request: Request, payload: RememberRequest) -> RememberResponse:
    cfg = cfg_of(request)
    try:
        return RememberResponse.model_validate(
            api.remember_fact(
                cfg,
                payload.text,
                key=payload.key,
                subject=payload.subject,
                remind=payload.remind,
                expires=payload.expires,
                revive=payload.revive,
                scope=payload.scope,
            )
        )
    except RuntimeError as exc:
        fail(400, str(exc))


@router.get(
    "/api/memory/recall",
    response_model=RecallResponse,
    openapi_extra={"summary": "Recall personal facts"},
)
def recall(
    request: Request,
    q: str = Query(default=""),
    limit: int = Query(default=10, ge=1, le=50),
    scope: str = Query(default=""),
) -> RecallResponse:
    cfg = cfg_of(request)
    try:
        with connection(cfg) as conn:
            return RecallResponse.model_validate(
                {
                    "items": api.recall_facts(
                        conn, cfg, q, limit=limit, scope=scope
                    )
                }
            )
    except RuntimeError as exc:
        fail(400, str(exc))


@router.get(
    "/api/memory/stale",
    response_model=RecallResponse,
    openapi_extra={"summary": "Facts that need a review"},
)
def stale(
    request: Request,
    days: int = Query(default=365, ge=1, le=3650),
    limit: int = Query(default=50, ge=1, le=200),
) -> RecallResponse:
    cfg = cfg_of(request)
    return RecallResponse.model_validate(
        {"items": api.stale_facts(cfg, days=days, limit=limit)}
    )


@router.post(
    "/api/memory/confirm",
    response_model=Fact,
    openapi_extra={"summary": "Confirm a fact and reset its decay"},
)
def confirm(request: Request, payload: ConfirmRequest) -> Fact:
    cfg = cfg_of(request)
    if not payload.key.strip():
        fail(400, "missing key")
    try:
        return Fact.model_validate(api.confirm_fact(cfg, payload.key))
    except RuntimeError as exc:
        fail(404, str(exc))


@router.get(
    "/api/memory/duplicates",
    response_model=DuplicatesResponse,
    openapi_extra={"summary": "Similar facts that can be merged"},
)
def duplicates(
    request: Request,
    threshold: float = Query(default=0.8, ge=0.5, le=1.0),
    limit: int = Query(default=20, ge=1, le=100),
) -> DuplicatesResponse:
    cfg = cfg_of(request)
    return DuplicatesResponse.model_validate(
        {"items": api.duplicate_facts(cfg, threshold, limit)}
    )


@router.post(
    "/api/memory/merge",
    response_model=MergeResponse,
    openapi_extra={"summary": "Merge a duplicate fact into another"},
)
def merge(request: Request, payload: MergeRequest) -> MergeResponse:
    cfg = cfg_of(request)
    try:
        return MergeResponse.model_validate(
            api.merge_facts(cfg, payload.keep, payload.drop)
        )
    except RuntimeError as exc:
        fail(400, str(exc))


@router.get(
    "/api/memory/export",
    response_model=MemoryExport,
    openapi_extra={"summary": "Export personal facts"},
)
def export_facts(request: Request) -> MemoryExport:
    return MemoryExport.model_validate(api.export_facts(cfg_of(request)))


@router.post(
    "/api/memory/import",
    response_model=MemoryImportResult,
    openapi_extra={"summary": "Import personal facts"},
)
def import_facts(
    request: Request, payload: MemoryImportRequest
) -> MemoryImportResult:
    return MemoryImportResult.model_validate(
        api.import_facts(
            cfg_of(request), [item.model_dump() for item in payload.facts]
        )
    )


@router.post(
    "/api/memory/forget",
    response_model=ForgetResponse,
    openapi_extra={"summary": "Move a personal fact to the trash"},
)
def forget(request: Request, payload: ForgetRequest) -> ForgetResponse:
    cfg = cfg_of(request)
    try:
        return ForgetResponse.model_validate(
            api.forget_fact(cfg, payload.key, payload.reason)
        )
    except RuntimeError as exc:
        fail(404, str(exc))


@router.get(
    "/api/memory/why",
    response_model=WhyResponse,
    openapi_extra={"summary": "Provenance for a personal fact"},
)
def why(request: Request, key: str = Query(default="")) -> WhyResponse:
    cfg = cfg_of(request)
    if not key.strip():
        fail(400, "missing key")
    try:
        return WhyResponse.model_validate(api.why_fact(cfg, key))
    except RuntimeError as exc:
        fail(404, str(exc))


@router.post(
    "/api/entities/rebuild",
    response_model=MemoryRebuildResponse,
    openapi_extra={"summary": "Rebuild entity memory"},
)
def rebuild(request: Request) -> MemoryRebuildResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        try:
            return MemoryRebuildResponse.model_validate(
                api.rebuild_entities(conn, cfg)
            )
        except RuntimeError as exc:
            fail(409, str(exc))
