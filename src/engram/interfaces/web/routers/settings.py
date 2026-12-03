"""Settings: describe, update, reset, export, import, impact and probes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request

from .... import api
from ....settings_registry import SECRET_KEYS
from ..requests import (
    SettingsImportRequest,
    SettingsResetAllRequest,
    SettingsResetRequest,
    SettingsTestRequest,
    SettingsUpdateRequest,
)
from ..schemas import (
    ConnectionResponse,
    SettingsExportResponse,
    SettingsImpactResponse,
    SettingsResetAllResponse,
    SettingsResetResponse,
    SettingsResponse,
    SettingsUpdateResponse,
)
from ..security import cfg_of, fail

router = APIRouter()


def _safe_changes(changes: dict) -> dict[str, dict[str, Any]]:
    return {
        key: (
            {"from": "(set)", "to": "(set)"} if key in SECRET_KEYS else value
        )
        for key, value in changes.items()
    }


@router.get("/api/settings", response_model=SettingsResponse)
async def settings_get(request: Request) -> SettingsResponse:
    cfg = cfg_of(request)
    return SettingsResponse.model_validate(api.settings_described(cfg))


@router.get(
    "/api/settings/impact",
    response_model=SettingsImpactResponse,
    openapi_extra={"summary": "Setting impact"},
)
async def settings_impact(
    request: Request, keys: str = Query(default="")
) -> SettingsImpactResponse:
    cfg = cfg_of(request)
    wanted = [item for item in keys.split(",") if item.strip()]
    return SettingsImpactResponse.model_validate(
        {"items": api.settings_impact(cfg, wanted)}
    )


@router.get(
    "/api/settings/export",
    response_model=SettingsExportResponse,
    openapi_extra={"summary": "Export settings"},
)
async def settings_export(request: Request) -> SettingsExportResponse:
    cfg = cfg_of(request)
    return SettingsExportResponse.model_validate(api.export_settings(cfg))


@router.post(
    "/api/settings",
    response_model=SettingsUpdateResponse,
    openapi_extra={"summary": "Change settings"},
)
async def settings_post(
    request: Request, payload: SettingsUpdateRequest | None = None
) -> SettingsUpdateResponse:
    body = payload or SettingsUpdateRequest()
    values = body.values
    if not isinstance(values, dict) or not values:
        fail(400, "no changes")
    cfg = cfg_of(request)
    try:
        result = api.update_settings(
            cfg, values, surface=str(body.surface or "web")
        )
    except RuntimeError as exc:
        fail(400, str(exc))
    return SettingsUpdateResponse.model_validate(
        {
            **result,
            "changes": _safe_changes(result["changes"]),
            "settings": api.settings_described(cfg)["settings"],
        }
    )


@router.post(
    "/api/settings/reset",
    response_model=SettingsResetResponse,
    openapi_extra={"summary": "Reset a setting"},
)
async def settings_reset(
    request: Request, payload: SettingsResetRequest | None = None
) -> SettingsResetResponse:
    body = payload or SettingsResetRequest()
    key = body.key.strip()
    if not key:
        fail(400, "missing key")
    cfg = cfg_of(request)
    try:
        result = api.reset_setting(cfg, key)
    except RuntimeError as exc:
        fail(400, str(exc))
    return SettingsResetResponse.model_validate(
        {**result, "settings": api.settings_described(cfg)["settings"]}
    )


@router.post(
    "/api/settings/reset-all",
    response_model=SettingsResetAllResponse,
    openapi_extra={"summary": "Reset all settings"},
)
async def settings_reset_all(
    request: Request, payload: SettingsResetAllRequest | None = None
) -> SettingsResetAllResponse:
    body = payload or SettingsResetAllRequest()
    if not body.confirm:
        fail(400, "confirmation is required")
    cfg = cfg_of(request)
    return SettingsResetAllResponse.model_validate(api.reset_all_settings(cfg))


@router.post(
    "/api/settings/import",
    response_model=SettingsUpdateResponse,
    openapi_extra={"summary": "Import settings"},
)
async def settings_import(
    request: Request, payload: SettingsImportRequest | None = None
) -> SettingsUpdateResponse:
    body = payload or SettingsImportRequest()
    text = body.text
    if not text.strip():
        fail(400, "the file is empty")
    cfg = cfg_of(request)
    try:
        result = api.import_settings(cfg, text)
    except RuntimeError as exc:
        fail(400, str(exc))
    return SettingsUpdateResponse.model_validate(
        {
            **result,
            "changes": _safe_changes(result["changes"]),
            "settings": api.settings_described(cfg)["settings"],
        }
    )


@router.post(
    "/api/settings/test",
    response_model=ConnectionResponse,
    openapi_extra={"summary": "Test a service"},
)
async def settings_test(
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
