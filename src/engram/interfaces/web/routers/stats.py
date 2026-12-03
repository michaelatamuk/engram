"""Stats, search, digest, graph and health reads."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.search import (
    AskRequest,
    AskResponse,
    Digest,
    GraphResponse,
    NeighbourhoodResponse,
    RelatedResponse,
    SearchResponse,
    Stats,
    TagsResponse,
    TimelineResponse,
    UsageResponse,
)
from ..contracts.settings import Health
from ..deps import connection
from ..security import cfg_of, fail

router = APIRouter()


@router.get("/api/stats", response_model=Stats)
def stats(request: Request) -> Stats:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return Stats.model_validate(api.stats(conn, cfg))


@router.get("/api/search", response_model=SearchResponse)
def search(
    request: Request,
    q: str = Query(default=""),
    explain: bool = Query(default=False),
) -> SearchResponse:
    cfg = cfg_of(request)
    question = q.strip()
    if not question:
        return SearchResponse(items=[])
    with connection(cfg) as conn:
        try:
            hits = api.search(
                conn, cfg, question, k=cfg.results_per_page, explain=explain
            )
        except RuntimeError as exc:
            return SearchResponse(items=[], error=str(exc))
    for hit in hits:
        hit["text"] = hit["text"][:2000]
    return SearchResponse.model_validate({"items": hits})


@router.get("/api/digest", response_model=Digest)
def digest(request: Request) -> Digest:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return Digest.model_validate(api.digest(conn, cfg))


@router.get("/api/related", response_model=RelatedResponse)
def related(
    request: Request, path: str = Query(default="")
) -> RelatedResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return RelatedResponse.model_validate({"items": api.related(conn, cfg, rel)})


@router.get("/api/tags", response_model=TagsResponse, openapi_extra={"summary": "All tags"})
def tags(request: Request) -> TagsResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return TagsResponse.model_validate({"items": api.tags(conn)})


@router.get(
    "/api/timeline",
    response_model=TimelineResponse,
    openapi_extra={"summary": "Monthly timeline"},
)
def timeline(
    request: Request, tag: str | None = Query(default=None)
) -> TimelineResponse:
    cfg = cfg_of(request)
    needle = (tag or "").strip() or None
    with connection(cfg) as conn:
        return TimelineResponse.model_validate(
            {"months": api.timeline(conn, cfg, needle)}
        )


@router.get("/api/graph", response_model=GraphResponse, openapi_extra={"summary": "Link graph"})
def graph(request: Request) -> GraphResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return GraphResponse.model_validate(api.graph(conn, cfg))


@router.get(
    "/api/neighbourhood",
    response_model=NeighbourhoodResponse,
    openapi_extra={"summary": "Nearby notes"},
)
def neighbourhood(
    request: Request, path: str = Query(default="")
) -> NeighbourhoodResponse:
    rel = path.strip()
    if not rel:
        fail(400, "missing path")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        try:
            return NeighbourhoodResponse.model_validate(
                api.neighbourhood(conn, cfg, rel)
            )
        except RuntimeError as exc:
            fail(404, str(exc))


@router.get("/api/health", response_model=Health)
def health(request: Request) -> Health:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return Health.model_validate(api.health(conn, cfg))


@router.get("/api/usage", response_model=UsageResponse)
def usage(request: Request, days: int = Query(default=30)) -> UsageResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return UsageResponse.model_validate(
            api.model_usage(conn, min(max(days, 1), 365))
        )


@router.post(
    "/api/ask",
    response_model=AskResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Ask a question"},
)
def ask(request: Request, payload: AskRequest | None = None) -> dict:
    body = payload or AskRequest()
    question = body.q.strip()
    if not question:
        fail(400, "empty question")
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        try:
            return api.answer(conn, cfg, question, history=body.history)
        except RuntimeError as exc:
            return {"error": str(exc)}
