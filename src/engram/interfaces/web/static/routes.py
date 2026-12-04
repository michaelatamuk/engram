"""The static routes, registered after every JSON route."""

from __future__ import annotations

import json

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse

from ..security import MAX_JSON_BODY, fail
from .downloads import (
    attachment_response,
    pdf_response,
    site_response,
    vault_response,
)
from .files import file_response, index_response


def register(app: FastAPI) -> None:
    @app.get("/", include_in_schema=False)
    def root(request: Request) -> Response:
        return index_response(request.app.state.static_dir)

    @app.get("/index.html", include_in_schema=False)
    def index_html(request: Request) -> Response:
        return index_response(request.app.state.static_dir)

    @app.get("/api/attachment", openapi_extra={"summary": "Serve an attachment"})
    def attachment(
        request: Request, path: str = Query(default="")
    ) -> Response:
        return attachment_response(request, path.strip())

    @app.get("/api/file", openapi_extra={"summary": "Serve a vault PDF"})
    def file(request: Request, path: str = Query(default="")) -> Response:
        return pdf_response(request, path.strip())

    @app.get("/api/export/vault", openapi_extra={"summary": "Download the vault"})
    def export_vault(request: Request) -> Response:
        return vault_response(request)

    @app.get(
        "/api/export/site",
        openapi_extra={"summary": "Download a read-only HTML site"},
    )
    def export_site(request: Request) -> Response:
        return site_response(request)

    @app.get("/{full_path:path}", include_in_schema=False)
    def static_or_get(full_path: str, request: Request) -> Response:
        path = "/" + full_path
        found = file_response(request.app.state.static_dir, full_path)
        if found is not None:
            return found

        # Single-page routes: anything without a file extension is the app.
        last = path.rsplit("/", 1)[-1]
        if not path.startswith("/api/") and "." not in last:
            found = file_response(request.app.state.static_dir, "index.html")
            if found is not None:
                return found

        fail(404, "not found")

    @app.post("/{full_path:path}", include_in_schema=False)
    async def post_fallback(request: Request) -> JSONResponse:
        # JSON routes are declared above; this keeps unknown POSTs consistent.
        try:
            raw = await request.body()
        except Exception:  # noqa: BLE001 - a disconnected client needs a response
            fail(400, "bad json")
        if len(raw) > MAX_JSON_BODY:
            fail(413, "request body is too large")
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            fail(400, "bad json")
        if not isinstance(body, dict):
            fail(400, "bad json")
        fail(404, "not found")
