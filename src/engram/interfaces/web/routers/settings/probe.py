"""Probe a provider service."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..... import api
from ...contracts.settings import ConnectionResponse, SettingsTestRequest
from ...security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/settings/test",
    response_model=ConnectionResponse,
    openapi_extra={"summary": "Test a service"},
)
def settings_test(
    request: Request, payload: SettingsTestRequest | None = None
) -> ConnectionResponse:
    body = payload or SettingsTestRequest()
    cfg = cfg_of(request)
    try:
        return ConnectionResponse.model_validate(
            api.test_connection(cfg, str(body.service or "answers"))
        )
    except RuntimeError as exc:
        fail(400, str(exc))
