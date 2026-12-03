"""FastAPI transport for the local web UI and the JSON API.

The route handlers in :mod:`routes` stay free of HTTP plumbing; this module
supplies auth, host checks, CSRF, rate limits, static files and streaming.
"""

from __future__ import annotations

import json
import secrets
import threading
import time
import webbrowser
from collections.abc import AsyncIterator
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict
from urllib.parse import quote, urlparse

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from starlette.concurrency import iterate_in_threadpool
from starlette.datastructures import UploadFile

from ... import api
from ...config import Settings
from ...config import load as load_config
from ...settings_registry import RESTART_FIELDS, settings_file
from ...store import sqlite
from . import auth, routes
from .schemas import (
    Digest,
    Health,
    HighlightsResponse,
    Job,
    LinksResponse,
    NoteResponse,
    ReadingResponse,
    RelatedResponse,
    ReviewsResponse,
    SearchResponse,
    SettingsResponse,
    Stats,
    UsageResponse,
)

DIST_DIR = Path(__file__).with_name("dist")

# Answer streams are cheap to start and expensive to hold; cap them.
_STREAMS = threading.BoundedSemaphore(4)
MAX_JSON_BODY = 2 * 1024 * 1024
MAX_UPLOAD_BODY = 64 * 1024 * 1024
MODEL_PATHS = {
    "/api/ask",
    "/api/ask/stream",
    "/api/verify",
    "/api/extract",
    "/api/search",
    "/api/capture/url",
    "/api/transcribe",
    "/api/settings/test",
}
_RATE_LOCK = threading.Lock()
_RATE: dict[str, list[float]] = {}

CSP = (
    "default-src 'self'; "
    "img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "manifest-src 'self'; "
    "worker-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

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

class Multipart(TypedDict):
    files: list[dict]
    fields: dict[str, str]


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


def _settings_mtime(home: Path) -> float:
    path = settings_file(home)
    try:
        return path.stat().st_mtime if path.is_file() else 0.0
    except OSError:
        return 0.0


def _reload_cfg(app: FastAPI) -> Settings:
    """Reload when the file changed; keep startup-only values frozen."""
    state = app.state
    cfg = state.cfg
    path = settings_file(cfg.home)
    try:
        mtime = path.stat().st_mtime if path.is_file() else 0.0
    except OSError:
        return cfg
    if mtime == state.settings_mtime:
        return cfg

    try:
        fresh = load_config(home=cfg.home)
    except Exception:  # noqa: BLE001 - a broken file must not drop the server
        return cfg

    state.cfg = replace(
        fresh,
        **{field: getattr(cfg, field) for field in RESTART_FIELDS},
    )
    state.settings_mtime = mtime
    return state.cfg


def _host_ok(cfg: Settings, host_header: str | None) -> bool:
    host = (host_header or "").strip().lower()
    host = host.split(":")[0] if not host.startswith("[") else host.split("]")[0] + "]"
    configured = {
        item.strip().lower()
        for item in cfg.allowed_hosts.split(",")
        if item.strip()
    }
    allowed = configured or {"localhost", "127.0.0.1", "[::1]"}
    return host in allowed


def _client_ip(cfg: Settings, request: Request) -> str:
    peer = request.client.host if request.client else ""
    if cfg.trust_proxy and peer in {"127.0.0.1", "::1"}:
        forwarded = (
            request.headers.get("cf-connecting-ip")
            or request.headers.get("x-forwarded-for")
            or ""
        )
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return peer


def _rate_ok(cfg: Settings, path: str, ip: str, csrf: str) -> bool:
    if path not in MODEL_PATHS:
        return True
    now = time.time()
    who = f"{csrf}:{ip}"
    with _RATE_LOCK:
        recent = [stamp for stamp in _RATE.get(who, []) if now - stamp < 60]
        if len(recent) >= cfg.rate_limit:
            _RATE[who] = recent
            return False
        recent.append(now)
        _RATE[who] = recent
    return True


def _origin_ok(cfg: Settings, request: Request, csrf: str) -> bool:
    """Same-origin (or allowlisted host) and a CSRF token for POSTs."""
    origin = request.headers.get("origin")
    if origin is None:
        return True
    parsed = urlparse(origin)
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    allowed = {
        item.strip().lower()
        for item in cfg.allowed_hosts.split(",")
        if item.strip()
    } or {"localhost", "127.0.0.1", "::1"}
    request_host = (request.headers.get("host") or "").split(":")[0].lower()
    if host not in allowed and host != request_host:
        return False
    return request.headers.get("x-csrf-token", "") == csrf


def _secure(response: Response) -> Response:
    response.headers.setdefault("Content-Security-Policy", CSP)
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def _json(payload: object, status: int = 200, headers: dict[str, str] | None = None) -> Response:
    return _secure(JSONResponse(payload, status_code=status, headers=headers))


def _error(message: str, status: int, headers: dict[str, str] | None = None) -> Response:
    return _json({"error": message}, status, headers)


def _unauthorized() -> Response:
    return _secure(
        Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="engram", charset="UTF-8"'},
        )
    )


def _static(root: Path, name: str) -> Response | None:
    """Serve any file under the static root, including nested folders."""
    target = (root / name).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    ctype = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
    return _secure(Response(target.read_bytes(), media_type=ctype))


def _index(static_dir: Path) -> Response:
    found = _static(static_dir, "index.html")
    if found is not None:
        return found
    return _secure(Response(MISSING_UI, media_type="text/html; charset=utf-8"))


def _attachment(request: Request) -> Response:
    cfg = request.app.state.cfg
    rel = (request.query_params.get("path") or "").strip()
    if not rel:
        return _error("missing path", 400)
    try:
        target = api.attachment_file(cfg, rel)
    except RuntimeError as exc:
        return _error(str(exc), 404)

    suffix = target.suffix.lower()
    if suffix not in api.ATTACHMENT_SUFFIXES:
        return _error("file type not allowed", 404)
    ctype = CONTENT_TYPES.get(suffix, "application/octet-stream")
    inline = suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}
    disposition = "inline" if inline else "attachment"
    return _secure(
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


def _export_vault(request: Request) -> Response:
    cfg = request.app.state.cfg
    try:
        result = api.export_vault_bytes(cfg)
    except RuntimeError as exc:
        return _error(str(exc), 500)
    return _secure(
        Response(
            result["data"],
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{result["filename"]}"'
            },
        )
    )


def _get(request: Request, path: str) -> Response:
    cfg = request.app.state.cfg
    status, payload = routes.get(cfg, path, request.url.query)
    return _json(payload, status)


def _post(request: Request, path: str, body: dict) -> Response:
    cfg = request.app.state.cfg
    status, payload = routes.post(cfg, path, body)
    return _json(payload, status)


async def _json_body(request: Request, path: str) -> tuple[dict | None, Response | None]:
    """Read a JSON object, keeping the legacy status codes for bad requests."""
    ctype = request.headers.get("content-type", "")
    if ctype.startswith("multipart/form-data"):
        return None, _error("not found", 404)
    try:
        raw = await request.body()
    except Exception:  # noqa: BLE001 - a disconnected client needs a response
        return None, _error("bad json", 400)
    if len(raw) > MAX_JSON_BODY:
        return None, _error("request body is too large", 413)
    try:
        body = json.loads(raw or b"{}")
    except json.JSONDecodeError:
        return None, _error("bad json", 400)
    if not isinstance(body, dict):
        return None, _error("bad json", 400)
    _ = path  # kept for symmetry with _post; callers pass the route path
    return body, None


async def _multipart(request: Request) -> Multipart | None:
    ctype = request.headers.get("content-type", "")
    if not ctype.startswith("multipart/form-data"):
        return None
    try:
        form = await request.form()
    except Exception:  # noqa: BLE001 - malformed multipart is a client error
        return None
    files: list[dict] = []
    fields: dict[str, str] = {}
    for name, value in form.multi_items():
        if isinstance(value, UploadFile):
            try:
                files.append(
                    {"filename": value.filename or "", "data": await value.read()}
                )
            finally:
                await value.close()
        else:
            fields[name] = str(value)
    return {"files": files, "fields": fields}


def _stream_answer(request: Request, body: dict) -> Response:
    question = (body.get("q") or "").strip()
    if not question:
        return _error("empty question", 400)
    if not _STREAMS.acquire(blocking=False):
        return _error("too many answers at once", 429)

    cfg = request.app.state.cfg

    def events_sync():
        with closing(sqlite.connect(cfg.db_path)) as conn:
            for event in api.answer_stream(
                conn, cfg, question, history=body.get("history")
            ):
                yield (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")

    async def events() -> AsyncIterator[bytes]:
        iterator = events_sync()
        try:
            async for chunk in iterate_in_threadpool(iterator):
                yield chunk
        except (BrokenPipeError, TimeoutError, ConnectionError):
            pass
        finally:
            iterator.close()
            _STREAMS.release()

    return _secure(
        StreamingResponse(
            events(),
            media_type="application/x-ndjson; charset=utf-8",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    )


def create_app(cfg: Settings, static_dir: Path | None = None) -> FastAPI:
    """Build the ASGI application. One app per process; state carries the cfg."""
    app = FastAPI(
        title="engram",
        version="0.1.0",
        description="Local-first knowledge base with cited answers.",
        redirect_slashes=False,
    )
    app.state.cfg = cfg
    app.state.static_dir = (static_dir or DIST_DIR).resolve()
    app.state.csrf = secrets.token_urlsafe(24)
    app.state.settings_mtime = _settings_mtime(cfg.home)

    @app.middleware("http")
    async def guard(request: Request, call_next) -> Response:
        cfg_now = _reload_cfg(app)
        request.state.cfg = cfg_now
        path = request.url.path

        if not _host_ok(cfg_now, request.headers.get("host")):
            return _error("host not allowed", 421)

        if path not in ("/healthz", "/readyz") or request.method != "GET":
            if not auth.check(request.headers.get("authorization", ""), cfg_now.token):
                return _unauthorized()
            if request.method == "POST" and not _origin_ok(
                cfg_now, request, app.state.csrf
            ):
                return _error("cross-origin request refused", 403)
            if not _rate_ok(
                cfg_now,
                path,
                _client_ip(cfg_now, request),
                app.state.csrf,
            ):
                return _error(
                    "too many requests; try again in a minute",
                    429,
                    headers={"Retry-After": "60"},
                )

        if request.method == "POST":
            length = int(request.headers.get("content-length") or 0)
            ctype = request.headers.get("content-type", "")
            multipart = ctype.startswith("multipart/form-data")
            if length > MAX_JSON_BODY and not multipart:
                return _error("request body is too large", 413)
            if multipart and length > MAX_UPLOAD_BODY:
                return _error("bad or oversized upload", 400)

        response = await call_next(request)
        return _secure(response)

    # ------------------------------------------------- health and security
    @app.get("/healthz", openapi_extra={"summary": "Liveness probe"})
    async def healthz() -> Response:
        return _json({"ok": True})

    @app.get("/readyz", openapi_extra={"summary": "Readiness probe"})
    async def readyz(request: Request) -> Response:
        cfg_now = request.app.state.cfg
        if not cfg_now.db_path.is_file():
            return _json(
                {
                    "ready": False,
                    "checks": {"index": False},
                    "files": 0,
                    "passages": 0,
                },
                503,
            )
        with closing(sqlite.connect(cfg_now.db_path)) as conn:
            payload = api.readyz(conn, cfg_now)
        return _json(payload, 200 if payload["ready"] else 503)

    @app.get("/api/csrf", openapi_extra={"summary": "Browser CSRF token"})
    async def csrf(request: Request) -> Response:
        return _json({"token": request.app.state.csrf})

    # ------------------------------------------------------------- binary
    @app.get("/api/attachment", openapi_extra={"summary": "Serve an attachment"})
    async def attachment(request: Request) -> Response:
        return _attachment(request)

    @app.get("/api/export/vault", openapi_extra={"summary": "Download the vault"})
    async def export_vault(request: Request) -> Response:
        return _export_vault(request)

    @app.get("/api/openapi.json", include_in_schema=False)
    async def api_openapi(request: Request) -> Response:
        return _json(request.app.openapi())

    # -------------------------------------------------------------- reads
    @app.get("/api/stats", response_model=Stats)
    async def stats(request: Request) -> Response:
        return _get(request, "/api/stats")

    @app.get("/api/search", response_model=SearchResponse)
    async def search(request: Request) -> Response:
        return _get(request, "/api/search")

    @app.get("/api/digest", response_model=Digest)
    async def digest(request: Request) -> Response:
        return _get(request, "/api/digest")

    @app.get("/api/related", response_model=RelatedResponse)
    async def related(request: Request) -> Response:
        return _get(request, "/api/related")

    @app.get("/api/note", response_model=NoteResponse)
    async def note(request: Request) -> Response:
        return _get(request, "/api/note")

    @app.get("/api/links", response_model=LinksResponse)
    async def links(request: Request) -> Response:
        return _get(request, "/api/links")

    @app.get("/api/tags", openapi_extra={"summary": "All tags"})
    async def tags(request: Request) -> Response:
        return _get(request, "/api/tags")

    @app.get("/api/timeline", openapi_extra={"summary": "Monthly timeline"})
    async def timeline(request: Request) -> Response:
        return _get(request, "/api/timeline")

    @app.get("/api/graph", openapi_extra={"summary": "Link graph"})
    async def graph(request: Request) -> Response:
        return _get(request, "/api/graph")

    @app.get("/api/neighbourhood", openapi_extra={"summary": "Nearby notes"})
    async def neighbourhood(request: Request) -> Response:
        return _get(request, "/api/neighbourhood")

    @app.get("/api/annotations", openapi_extra={"summary": "Annotations"})
    async def annotations_get(request: Request) -> Response:
        return _get(request, "/api/annotations")

    @app.get("/api/notes/list", openapi_extra={"summary": "List notes"})
    async def notes_list(request: Request) -> Response:
        return _get(request, "/api/notes/list")

    @app.get("/api/properties", openapi_extra={"summary": "Note properties"})
    async def properties(request: Request) -> Response:
        return _get(request, "/api/properties")

    @app.get("/api/schema", openapi_extra={"summary": "Property schema"})
    async def schema_get(request: Request) -> Response:
        return _get(request, "/api/schema")

    @app.get("/api/settings", response_model=SettingsResponse)
    async def settings_get(request: Request) -> Response:
        return _get(request, "/api/settings")

    @app.get("/api/settings/impact", openapi_extra={"summary": "Setting impact"})
    async def settings_impact(request: Request) -> Response:
        return _get(request, "/api/settings/impact")

    @app.get("/api/settings/export", openapi_extra={"summary": "Export settings"})
    async def settings_export(request: Request) -> Response:
        return _get(request, "/api/settings/export")

    @app.get("/api/health", response_model=Health)
    async def health(request: Request) -> Response:
        return _get(request, "/api/health")

    @app.get("/api/usage", response_model=UsageResponse)
    async def usage(request: Request) -> Response:
        return _get(request, "/api/usage")

    @app.get("/api/export/note", openapi_extra={"summary": "Export one note"})
    async def export_note(request: Request) -> Response:
        return _get(request, "/api/export/note")

    @app.get("/api/export/digest", openapi_extra={"summary": "Export the digest"})
    async def export_digest(request: Request) -> Response:
        return _get(request, "/api/export/digest")

    @app.get("/api/reading", response_model=ReadingResponse)
    async def reading_get(request: Request) -> Response:
        return _get(request, "/api/reading")

    @app.get("/api/highlights", response_model=HighlightsResponse)
    async def highlights_get(request: Request) -> Response:
        return _get(request, "/api/highlights")

    @app.get("/api/highlights/export", openapi_extra={"summary": "Export highlight"})
    async def highlights_export(request: Request) -> Response:
        return _get(request, "/api/highlights/export")

    @app.get("/api/pdf", openapi_extra={"summary": "PDF passages"})
    async def pdf(request: Request) -> Response:
        return _get(request, "/api/pdf")

    @app.get("/api/reviews/due", response_model=ReviewsResponse)
    async def reviews_due(request: Request) -> Response:
        return _get(request, "/api/reviews/due")

    @app.get("/api/jobs/{job_id}", response_model=Job)
    async def job_get(job_id: str, request: Request) -> Response:
        return _get(request, f"/api/jobs/{job_id}")

    # -------------------------------------------------------------- writes
    @app.post("/api/ask", openapi_extra={"summary": "Ask a question"})
    async def ask(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/ask")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/ask", body)

    @app.post("/api/ask/stream", openapi_extra={"summary": "Stream an answer"})
    async def ask_stream(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/ask/stream")
        if failure is not None:
            return failure
        assert body is not None
        return _stream_answer(request, body)

    @app.post("/api/notes", openapi_extra={"summary": "Create or edit a note"})
    async def notes_create(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes", body)

    @app.post("/api/notes/rename", openapi_extra={"summary": "Rename a note"})
    async def notes_rename(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes/rename")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes/rename", body)

    @app.post("/api/notes/delete", openapi_extra={"summary": "Delete a note"})
    async def notes_delete(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes/delete")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes/delete", body)

    @app.post("/api/notes/tags", openapi_extra={"summary": "Set note tags"})
    async def notes_tags(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes/tags")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes/tags", body)

    @app.post("/api/notes/bulk", openapi_extra={"summary": "Bulk note action"})
    async def notes_bulk(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes/bulk")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes/bulk", body)

    @app.post("/api/notes/undo", openapi_extra={"summary": "Undo a bulk action"})
    async def notes_undo(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes/undo")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes/undo", body)

    @app.post("/api/notes/property", openapi_extra={"summary": "Set a property"})
    async def notes_property(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/notes/property")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/notes/property", body)

    @app.post("/api/annotations", openapi_extra={"summary": "Add an annotation"})
    async def annotations_create(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/annotations")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/annotations", body)

    @app.post("/api/annotations/delete", openapi_extra={"summary": "Remove an annotation"})
    async def annotations_delete(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/annotations/delete")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/annotations/delete", body)

    @app.post("/api/schema", openapi_extra={"summary": "Save the property schema"})
    async def schema_post(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/schema")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/schema", body)

    @app.post("/api/feedback", openapi_extra={"summary": "Record answer feedback"})
    async def feedback(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/feedback")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/feedback", body)

    @app.post("/api/verify", openapi_extra={"summary": "Verify an answer"})
    async def verify(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/verify")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/verify", body)

    @app.post("/api/extract", openapi_extra={"summary": "Extract a table"})
    async def extract(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/extract")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/extract", body)

    @app.post("/api/capture/url", openapi_extra={"summary": "Capture a URL"})
    async def capture_url(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/capture/url")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/capture/url", body)

    @app.post("/api/settings", openapi_extra={"summary": "Change settings"})
    async def settings_post(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/settings")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/settings", body)

    @app.post("/api/settings/reset", openapi_extra={"summary": "Reset a setting"})
    async def settings_reset(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/settings/reset")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/settings/reset", body)

    @app.post("/api/settings/reset-all", openapi_extra={"summary": "Reset all settings"})
    async def settings_reset_all(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/settings/reset-all")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/settings/reset-all", body)

    @app.post("/api/settings/import", openapi_extra={"summary": "Import settings"})
    async def settings_import(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/settings/import")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/settings/import", body)

    @app.post("/api/settings/test", openapi_extra={"summary": "Test a service"})
    async def settings_test(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/settings/test")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/settings/test", body)

    @app.post("/api/jobs/reindex", openapi_extra={"summary": "Start a reindex"})
    async def jobs_reindex(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/jobs/reindex")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/jobs/reindex", body)

    @app.post("/api/reading", openapi_extra={"summary": "Save a reading item"})
    async def reading_post(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/reading")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/reading", body)

    @app.post("/api/reading/status", openapi_extra={"summary": "Set reading status"})
    async def reading_status(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/reading/status")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/reading/status", body)

    @app.post("/api/highlights/note", openapi_extra={"summary": "Highlight to note"})
    async def highlights_note(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/highlights/note")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/highlights/note", body)

    @app.post("/api/reviews", openapi_extra={"summary": "Add a review card"})
    async def reviews_add(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/reviews")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/reviews", body)

    @app.post("/api/reviews/answer", openapi_extra={"summary": "Answer a review card"})
    async def reviews_answer(request: Request) -> Response:
        body, failure = await _json_body(request, "/api/reviews/answer")
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/api/reviews/answer", body)

    # ----------------------------------------------------------- multipart
    @app.post("/api/upload", openapi_extra={"summary": "Upload files"})
    async def upload(request: Request) -> Response:
        parts = await _multipart(request)
        if parts is None:
            return _error("bad or oversized upload", 400)
        status, payload = routes.upload(request.app.state.cfg, parts["files"])
        return _json(payload, status)

    @app.post("/api/transcribe", openapi_extra={"summary": "Transcribe a recording"})
    async def transcribe(request: Request) -> Response:
        parts = await _multipart(request)
        if parts is None:
            return _error("bad or oversized upload", 400)
        files = parts["files"]
        if not files:
            return _error("no recording", 400)
        status, payload = routes.transcribe_and_capture(
            request.app.state.cfg,
            files[0]["filename"],
            files[0]["data"],
        )
        return _json(payload, status)

    @app.post("/share", openapi_extra={"summary": "PWA share target"})
    async def share(request: Request) -> Response:
        parts = await _multipart(request)
        if parts is None:
            return _error("bad or oversized upload", 400)
        status, payload = routes.share(request.app.state.cfg, parts["fields"])
        if status == 200 and isinstance(payload, dict) and payload.get("path"):
            return RedirectResponse(
                "/note?path=" + quote(str(payload["path"]), safe=""),
                status_code=303,
            )
        return _json(payload, status)

    # ----------------------------------------------------------- catch-alls
    @app.get("/", include_in_schema=False)
    async def root(request: Request) -> Response:
        return _index(request.app.state.static_dir)

    @app.get("/index.html", include_in_schema=False)
    async def index_html(request: Request) -> Response:
        return _index(request.app.state.static_dir)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def static_or_get(full_path: str, request: Request) -> Response:
        path = "/" + full_path
        found = _static(request.app.state.static_dir, full_path)
        if found is not None:
            return found

        # Single-page routes: anything without a file extension is the app.
        last = path.rsplit("/", 1)[-1]
        if not path.startswith("/api/") and "." not in last:
            found = _static(request.app.state.static_dir, "index.html")
            if found is not None:
                return found

        status, payload = routes.get(
            request.app.state.cfg, path, request.url.query
        )
        return _json(payload, status)

    @app.post("/{full_path:path}", include_in_schema=False)
    async def post_fallback(full_path: str, request: Request) -> Response:
        ctype = request.headers.get("content-type", "")
        if ctype.startswith("multipart/form-data"):
            return _error("not found", 404)
        body, failure = await _json_body(request, "/" + full_path)
        if failure is not None:
            return failure
        assert body is not None
        return _post(request, "/" + full_path, body)

    return app


def _daily_digest(cfg: Settings) -> None:
    """Write one digest note a day at the configured time (S11.7)."""
    written = ""
    while True:
        try:
            current = load_config(home=cfg.home)
            now = datetime.now(UTC).astimezone()
            today = now.date().isoformat()
            if (
                current.daily_digest
                and written != today
                and now.strftime("%H:%M") >= current.digest_time
            ):
                with closing(sqlite.connect(current.db_path)) as conn:
                    data = api.digest(conn, current)
                api.write_digest(current, data)
                written = today
        except Exception:  # noqa: BLE001 - a digest must not stop the app
            pass
        time.sleep(60)


def _research_loop(cfg: Settings) -> None:
    while True:
        try:
            current = load_config(home=cfg.home)
            api.run_research(current)
        except Exception:  # noqa: BLE001 - research must not stop the app
            pass
        time.sleep(1800)


def serve(
    cfg: Settings | None = None,
    host: str = "127.0.0.1",
    port: int = 7843,
    open_browser: bool = False,
) -> None:
    """Run the FastAPI app with uvicorn, keeping the original CLI output."""
    cfg = cfg or load_config()
    app = create_app(cfg)

    import socket

    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    family, type_, proto, _, address = infos[0]
    sock = socket.socket(family, type_, proto)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(address)
    except OSError:
        if port == 0:
            sock.close()
            raise
        print(f"port {port} is busy, taking a free one")
        sock.close()
        sock = socket.socket(family, type_, proto)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((address[0], 0))
    sock.listen(2048)
    actual = sock.getsockname()[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{shown}:{actual}/"

    print(f"engram ui  {url}")
    print(f"bind       {host}:{actual}   auth: {'on' if cfg.token else 'off'}")
    print(f"vault      {cfg.vault}")

    watcher = None
    if cfg.watch:
        from ..watcher import Watcher

        watcher = Watcher(cfg, cfg.watch_interval).start()
        print(f"watch      on ({cfg.watch_interval:g}s)")

    if cfg.daily_digest:
        threading.Thread(target=_daily_digest, args=(cfg,), daemon=True).start()
        print("digest     one note a day")

    threading.Thread(target=_research_loop, args=(cfg,), daemon=True).start()

    print("ctrl+c to stop")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    config = uvicorn.Config(
        app,
        host=host,
        port=actual,
        log_level="warning",
        access_log=False,
        proxy_headers=False,
        server_header=False,
    )
    server = uvicorn.Server(config)
    try:
        server.run(sockets=[sock])
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        if watcher is not None:
            watcher.stop()
        sock.close()
