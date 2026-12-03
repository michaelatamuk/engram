"""The built client, its SPA fallback, and binary downloads."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse

from ... import api
from .security import MAX_JSON_BODY, cfg_of, fail, secure

DIST_DIR = Path(__file__).with_name("dist")

MISSING_UI = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>engram</title>
<style>body{font:15px/1.6 system-ui;margin:0;background:#F7F5EF;color:#1A1A1A}
main{max-width:560px;margin:12vh auto;padding:0 24px}
code{background:#EDE9E1;padding:2px 6px;border-radius:4px}</style>
</head><body><main>
<h1>engram</h1>
<p>The web client is not built yet.</p>
<p>Run <code>npm --prefix web install &amp;&amp; npm --prefix web run build</code>,
then reload.</p>
<p>Everything else works already: <code>engram find</code>,
<code>engram ask</code>, MCP.</p>
</main></body></html>
"""

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".zip": "application/zip",
}


def file_response(root: Path, name: str) -> Response | None:
    """Serve any file under the static root, including nested folders."""
    target = (root / name).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    ctype = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
    return secure(Response(target.read_bytes(), media_type=ctype))


def index_response(static_dir: Path) -> Response:
    found = file_response(static_dir, "index.html")
    if found is not None:
        return found
    return secure(Response(MISSING_UI, media_type="text/html; charset=utf-8"))


def attachment_response(request: Request, rel: str) -> Response:
    cfg = cfg_of(request)
    if not rel:
        fail(400, "missing path")
    try:
        target = api.attachment_file(cfg, rel)
    except RuntimeError as exc:
        fail(404, str(exc))

    suffix = target.suffix.lower()
    if suffix not in api.ATTACHMENT_SUFFIXES:
        fail(404, "file type not allowed")
    ctype = CONTENT_TYPES.get(suffix, "application/octet-stream")
    inline = suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}
    disposition = "inline" if inline else "attachment"
    return secure(
        Response(
            target.read_bytes(),
            media_type=ctype,
            headers={
                "Content-Disposition": f'{disposition}; filename="{target.name}"',
                "Cache-Control": "private, max-age=86400",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )
    )


def pdf_response(request: Request, rel: str) -> Response:
    """Serve a vault PDF for the canvas reader, never any other file type."""
    cfg = cfg_of(request)
    if not rel:
        fail(400, "missing path")
    try:
        target = api.pdf_file(cfg, rel)
    except RuntimeError as exc:
        fail(404, str(exc))

    return secure(
        Response(
            target.read_bytes(),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{target.name}"',
                "Cache-Control": "private, max-age=86400",
            },
        )
    )


def vault_response(request: Request) -> Response:
    cfg = cfg_of(request)
    try:
        result = api.export_vault_bytes(cfg)
    except RuntimeError as exc:
        fail(500, str(exc))
    return secure(
        Response(
            result["data"],
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{result["filename"]}"'
            },
        )
    )


def register(app: FastAPI) -> None:
    @app.get("/", include_in_schema=False)
    async def root(request: Request) -> Response:
        return index_response(request.app.state.static_dir)

    @app.get("/index.html", include_in_schema=False)
    async def index_html(request: Request) -> Response:
        return index_response(request.app.state.static_dir)

    @app.get("/api/attachment", openapi_extra={"summary": "Serve an attachment"})
    async def attachment(
        request: Request, path: str = Query(default="")
    ) -> Response:
        return attachment_response(request, path.strip())

    @app.get("/api/file", openapi_extra={"summary": "Serve a vault PDF"})
    async def file(request: Request, path: str = Query(default="")) -> Response:
        return pdf_response(request, path.strip())

    @app.get("/api/export/vault", openapi_extra={"summary": "Download the vault"})
    async def export_vault(request: Request) -> Response:
        return vault_response(request)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def static_or_get(full_path: str, request: Request) -> Response:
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


__all__ = ["DIST_DIR", "MISSING_UI", "file_response", "register"]
