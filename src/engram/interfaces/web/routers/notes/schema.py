"""Property schema endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..... import api
from ...contracts.notes import (
    SchemaResponse,
    SchemaSaveRequest,
    SchemaSaveResponse,
)
from ...security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/schema",
    response_model=SchemaResponse,
    openapi_extra={"summary": "Property schema"},
)
def schema_get(request: Request) -> SchemaResponse:
    cfg = cfg_of(request)
    return SchemaResponse.model_validate({"properties": api.property_schema(cfg)})


@router.post(
    "/api/schema",
    response_model=SchemaSaveResponse,
    openapi_extra={"summary": "Save the property schema"},
)
def schema_post(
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
