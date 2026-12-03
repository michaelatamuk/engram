"""Saved searches and the research runner."""

from __future__ import annotations

from fastapi import APIRouter, Request

from .... import api
from ..contracts.research import (
    ResearchRequest,
    ResearchResponse,
    SavedRemoveRequest,
    SavedRemoveResponse,
    SavedSearch,
    SavedSearchesResponse,
    SavedSearchRequest,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/saved",
    response_model=SavedSearchesResponse,
    openapi_extra={"summary": "Saved searches"},
)
def saved_list(request: Request) -> SavedSearchesResponse:
    cfg = cfg_of(request)
    return SavedSearchesResponse.model_validate(
        {"items": api.saved_searches(cfg)}
    )


@router.post(
    "/api/saved",
    response_model=SavedSearch,
    openapi_extra={"summary": "Save or update a search"},
)
def saved_add(
    request: Request, payload: SavedSearchRequest | None = None
) -> SavedSearch:
    body = payload or SavedSearchRequest()
    name = body.name.strip()
    query = body.query.strip()
    if not name or not query:
        fail(400, "name and query are required")
    cfg = cfg_of(request)
    try:
        result = api.add_saved_search(cfg, name, query, body.frequency)
    except RuntimeError as exc:
        fail(400, str(exc))
    return SavedSearch.model_validate(result)


@router.post(
    "/api/saved/remove",
    response_model=SavedRemoveResponse,
    openapi_extra={"summary": "Remove a saved search"},
)
def saved_remove(
    request: Request, payload: SavedRemoveRequest | None = None
) -> SavedRemoveResponse:
    body = payload or SavedRemoveRequest()
    name = body.name.strip()
    if not name:
        fail(400, "missing name")
    cfg = cfg_of(request)
    return SavedRemoveResponse.model_validate(
        api.remove_saved_search(cfg, name)
    )


@router.post(
    "/api/research",
    response_model=ResearchResponse,
    openapi_extra={"summary": "Run research for saved searches"},
)
def research(
    request: Request, payload: ResearchRequest | None = None
) -> ResearchResponse:
    body = payload or ResearchRequest()
    name = (body.name or "").strip() or None
    cfg = cfg_of(request)
    try:
        written = api.run_research(cfg, name, force=body.force)
    except RuntimeError as exc:
        fail(409, str(exc))
    return ResearchResponse.model_validate({"written": written})
