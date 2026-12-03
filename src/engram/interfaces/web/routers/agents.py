"""Read-only agent activity for the settings page."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.operations import AgentActivityResponse
from ..deps import connection
from ..security import cfg_of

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
