"""Entity memory reads and rebuild."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.memory import (
    EntitiesResponse,
    MemoryRebuildResponse,
    MemoryRecord,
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
