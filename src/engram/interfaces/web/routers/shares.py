"""Read-only public note links."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from .... import api
from ..contracts.shares import (
    ShareRequest,
    ShareRevoked,
    ShareRevokeRequest,
    SharesResponse,
    ShareToken,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/shares",
    response_model=SharesResponse,
    openapi_extra={"summary": "Active public note links"},
)
def shares(request: Request) -> SharesResponse:
    return SharesResponse.model_validate(
        {"items": api.list_shares(cfg_of(request))}
    )


@router.post(
    "/api/shares",
    response_model=ShareToken,
    openapi_extra={"summary": "Create or rotate a public note link"},
)
def create(request: Request, payload: ShareRequest) -> ShareToken:
    if not payload.path.strip():
        fail(400, "missing path")
    try:
        return ShareToken.model_validate(
            api.create_share(cfg_of(request), payload.path)
        )
    except RuntimeError as exc:
        fail(404, str(exc))


@router.post(
    "/api/shares/revoke",
    response_model=ShareRevoked,
    openapi_extra={"summary": "Revoke a public note link"},
)
def revoke(request: Request, payload: ShareRevokeRequest) -> ShareRevoked:
    return ShareRevoked.model_validate(
        api.revoke_share(cfg_of(request), payload.id)
    )


@router.get(
    "/s/{token}",
    response_class=HTMLResponse,
    openapi_extra={"summary": "Read a shared note"},
)
def public_note(request: Request, token: str) -> HTMLResponse:
    cfg = cfg_of(request)
    try:
        path = api.resolve_share(cfg, token)
        page = api.export_note(cfg, path, as_html=True)["text"]
    except RuntimeError as exc:
        fail(404, str(exc))
    return HTMLResponse(
        page,
        headers={
            "Cache-Control": "no-store",
            "X-Robots-Tag": "noindex, nofollow",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": (
                "default-src 'none'; style-src 'unsafe-inline'; "
                "img-src data: https:; base-uri 'none'; "
                "form-action 'none'; sandbox"
            ),
        },
    )
