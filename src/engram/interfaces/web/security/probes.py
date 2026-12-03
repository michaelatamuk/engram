"""Health, readiness and CSRF probe endpoints."""

from __future__ import annotations

from contextlib import closing

from fastapi import APIRouter, Request, Response

from .... import api
from ....store import sqlite
from ..contracts.common import Csrf, Healthz, Readyz
from .config import cfg_of

router = APIRouter()


@router.get(
    "/healthz", response_model=Healthz, openapi_extra={"summary": "Liveness probe"}
)
def healthz() -> Healthz:
    return Healthz(ok=True)


@router.get(
    "/readyz", response_model=Readyz, openapi_extra={"summary": "Readiness probe"}
)
def readyz(request: Request, response: Response) -> Readyz:
    cfg_now = cfg_of(request)
    if not cfg_now.db_path.is_file():
        response.status_code = 503
        return Readyz(
            ready=False,
            checks={"index": False},
            files=0,
            passages=0,
        )
    with closing(sqlite.connect(cfg_now.db_path)) as conn:
        payload = api.readyz(conn, cfg_now)
    if not payload["ready"]:
        response.status_code = 503
    return Readyz.model_validate(payload)


@router.get(
    "/api/csrf",
    response_model=Csrf,
    openapi_extra={"summary": "Browser CSRF token"},
)
def csrf(request: Request) -> Csrf:
    return Csrf(token=request.app.state.csrf)
