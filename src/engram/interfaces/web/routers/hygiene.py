"""Vault health endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.hygiene import HygieneReport
from ..deps import connection
from ..security import cfg_of

router = APIRouter()


@router.get(
    "/api/hygiene",
    response_model=HygieneReport,
    openapi_extra={"summary": "Vault health report"},
)
def hygiene(
    request: Request, stale_days: int = Query(default=90)
) -> HygieneReport:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return HygieneReport.model_validate(
            api.hygiene(conn, cfg, stale_days=min(max(stale_days, 1), 3650))
        )
