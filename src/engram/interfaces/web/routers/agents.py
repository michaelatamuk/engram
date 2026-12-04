"""Read-only agent activity for the settings page."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.operations import (
    AgentActivityResponse,
    AgentSummary,
    AgentTokenCreate,
    AgentTokenCreated,
    AgentTokenRevoke,
    AgentTokenRevoked,
    AgentTokensResponse,
)
from ..deps import connection
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/agents/activity",
    response_model=AgentActivityResponse,
    openapi_extra={"summary": "Recent MCP tool calls"},
)
def agent_activity(
    request: Request, limit: int = Query(default=50, ge=1, le=200)
) -> AgentActivityResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return AgentActivityResponse.model_validate(
            {"items": api.agent_activity(conn, limit)}
        )


@router.get(
    "/api/agents/summary",
    response_model=AgentSummary,
    openapi_extra={"summary": "Agent call totals and latency"},
)
def agent_summary(request: Request) -> AgentSummary:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return AgentSummary.model_validate(api.agent_summary(conn))


@router.get(
    "/api/agents/tokens",
    response_model=AgentTokensResponse,
    openapi_extra={"summary": "List MCP tokens"},
)
def agent_tokens(request: Request) -> AgentTokensResponse:
    cfg = cfg_of(request)
    return AgentTokensResponse.model_validate(
        {"items": api.list_tokens(cfg)}
    )


@router.post(
    "/api/agents/tokens",
    response_model=AgentTokenCreated,
    openapi_extra={"summary": "Create an MCP token"},
)
def create_agent_token(
    request: Request, payload: AgentTokenCreate
) -> AgentTokenCreated:
    cfg = cfg_of(request)
    try:
        return AgentTokenCreated.model_validate(
            api.create_token(
                cfg,
                payload.name,
                payload.scopes,
                fact_scopes=payload.fact_scopes,
            )
        )
    except RuntimeError as exc:
        fail(400, str(exc))


@router.post(
    "/api/agents/tokens/revoke",
    response_model=AgentTokenRevoked,
    openapi_extra={"summary": "Revoke an MCP token"},
)
def revoke_agent_token(
    request: Request, payload: AgentTokenRevoke
) -> AgentTokenRevoked:
    cfg = cfg_of(request)
    try:
        return AgentTokenRevoked.model_validate(
            api.revoke_token(cfg, payload.name)
        )
    except RuntimeError as exc:
        fail(404, str(exc))
