"""Auth, Host, Origin/CSRF, rate limits, body caps and security headers.

The middleware here is the only place that knows about HTTP policy. Routers
raise :class:`fastapi.HTTPException`; this module turns that into the JSON
error shape the client expects.
"""

from __future__ import annotations

import json
import os
import threading
import time
from contextlib import closing
from dataclasses import replace
from typing import NoReturn
from urllib.parse import urlparse

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ... import api
from ...config import Settings
from ...config import load as load_config
from ...settings_registry import RESTART_FIELDS, settings_file
from ...store import sqlite
from . import auth
from .schemas import Csrf, Healthz, Readyz

# Answer streams are cheap to start and expensive to hold; cap them.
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
MULTIPART_PATHS = {"/api/upload", "/api/transcribe", "/share"}
_OPEN_PATHS = {"/healthz", "/readyz"}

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

_RATE_LOCK = threading.Lock()
_RATE: dict[str, list[float]] = {}

router = APIRouter()


def settings_mtime(home) -> float:
    path = settings_file(home)
    try:
        return path.stat().st_mtime if path.is_file() else 0.0
    except OSError:
        return 0.0


def reload_cfg(app: FastAPI) -> Settings:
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


def cfg_of(request: Request) -> Settings:
    return getattr(request.state, "cfg", request.app.state.cfg)


def host_ok(cfg: Settings, host_header: str | None) -> bool:
    host = (host_header or "").strip().lower()
    host = host.split(":")[0] if not host.startswith("[") else host.split("]")[0] + "]"
    configured = {
        item.strip().lower()
        for item in cfg.allowed_hosts.split(",")
        if item.strip()
    }
    allowed = configured or {"localhost", "127.0.0.1", "[::1]"}
    return host in allowed


def client_ip(cfg: Settings, request: Request) -> str:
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


def rate_ok(cfg: Settings, path: str, ip: str, csrf: str) -> bool:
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


def origin_ok(cfg: Settings, request: Request, csrf: str) -> bool:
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


def secure(response: Response) -> Response:
    response.headers.setdefault("Content-Security-Policy", CSP)
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def error(message: str, status: int, headers: dict[str, str] | None = None) -> Response:
    return secure(JSONResponse({"error": message}, status_code=status, headers=headers))


def unauthorized() -> Response:
    return secure(
        Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="engram", charset="UTF-8"'},
        )
    )


def fail(status: int, message: str) -> NoReturn:
    """Raise a business error that the exception handler renders as JSON."""
    raise HTTPException(status_code=status, detail=message)


def _body_too_large_message(path: str, ctype: str) -> str:
    if ctype.startswith("multipart/form-data") and path in MULTIPART_PATHS:
        return "bad or oversized upload"
    return "request body is too large"


def ensure_single_worker() -> None:
    """Refuse to start with several workers; the live state is per process.

    CSRF tokens, rate-limit buckets, the stream semaphore and the background
    loops are process-local. A multi-worker deploy would silently multiply
    them, so fail early instead.
    """
    raw = os.getenv("WEB_CONCURRENCY", "").strip()
    if not raw:
        return
    try:
        workers = int(raw)
    except ValueError:
        return
    if workers > 1:
        raise RuntimeError(
            "engram keeps CSRF, rate limits and background jobs in one process; "
            "run a single worker (WEB_CONCURRENCY=1)"
        )


async def _send_json(send: Send, status: int, message: str) -> None:
    body = json.dumps({"error": message}).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class _BodyTooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Count the bytes a request actually sends, not just Content-Length.

    A chunked body has no declared length, so a header-only check lets it grow
    without bound. For JSON this wrapper drains up to the limit and replays the
    body, so an oversized request is rejected before the parser sees it. For
    multipart uploads it counts as Starlette streams into spooled files, which
    avoids buffering a second copy of a large upload.
    """

    def __init__(
        self,
        app: ASGIApp,
        json_limit: int = MAX_JSON_BODY,
        upload_limit: int = MAX_UPLOAD_BODY,
    ) -> None:
        self.app = app
        self.json_limit = json_limit
        self.upload_limit = upload_limit

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http" or scope.get("method") not in {
            "POST",
            "PUT",
            "PATCH",
        }:
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        path = str(scope.get("path") or "")
        ctype = headers.get("content-type") or ""
        multipart = ctype.startswith("multipart/form-data")
        upload = multipart and path in MULTIPART_PATHS
        limit = self.upload_limit if upload else self.json_limit
        status = 400 if upload else 413
        message = _body_too_large_message(path, ctype)

        encoding = (headers.get("content-encoding") or "").lower()
        if encoding not in ("", "identity"):
            await _send_json(send, 415, "content encoding is not supported")
            return

        declared = headers.get("content-length")
        if declared is not None:
            try:
                length = int(declared)
            except ValueError:
                await _send_json(send, 400, "bad content length")
                return
            if length < 0:
                await _send_json(send, 400, "bad content length")
                return
            if length > limit:
                await _send_json(send, status, message)
                return

        if upload:
            await self._stream_upload(scope, receive, send, limit, status, message)
            return

        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunk = event.get("body", b"")
            if chunk:
                body.extend(chunk)
                if len(body) > limit:
                    await _send_json(send, status, message)
                    return
            if not event.get("more_body", False):
                break

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                # StreamingResponse listens for http.disconnect after the
                # body. The original receive blocks there; returning an empty
                # body forever would spin the listener.
                return await receive()
            replayed = True
            return {
                "type": "http.request",
                "body": bytes(body),
                "more_body": False,
            }

        await self.app(scope, replay, send)

    async def _stream_upload(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        limit: int,
        status: int,
        message: str,
    ) -> None:
        received = 0
        started = False

        async def limited_receive() -> Message:
            nonlocal received
            event = await receive()
            if event["type"] == "http.request":
                received += len(event.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge
            return event

        async def tracked_send(event: Message) -> None:
            nonlocal started
            if event["type"] == "http.response.start":
                started = True
            await send(event)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if started:
                raise
            await _send_json(send, status, message)


def install(
    app: FastAPI,
    *,
    json_body_limit: int = MAX_JSON_BODY,
    upload_body_limit: int = MAX_UPLOAD_BODY,
) -> None:
    app.add_middleware(
        BodyLimitMiddleware,
        json_limit=json_body_limit,
        upload_limit=upload_body_limit,
    )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        cfg_now = reload_cfg(app)
        request.state.cfg = cfg_now
        path = request.url.path
        method = request.method

        if not host_ok(cfg_now, request.headers.get("host")):
            return error("host not allowed", 421)

        if path not in _OPEN_PATHS or method != "GET":
            if not auth.check(request.headers.get("authorization", ""), cfg_now.token):
                return unauthorized()
            if method == "POST" and not origin_ok(cfg_now, request, app.state.csrf):
                return error("cross-origin request refused", 403)
            if not rate_ok(
                cfg_now,
                path,
                client_ip(cfg_now, request),
                app.state.csrf,
            ):
                return error(
                    "too many requests; try again in a minute",
                    429,
                    headers={"Retry-After": "60"},
                )

        if method == "POST":
            try:
                length = int(request.headers.get("content-length") or 0)
            except ValueError:
                length = 0
            ctype = request.headers.get("content-type", "")
            multipart = ctype.startswith("multipart/form-data")
            if length > MAX_JSON_BODY and not multipart:
                return error(_body_too_large_message(path, ctype), 413)
            if multipart and length > MAX_UPLOAD_BODY:
                return error("bad or oversized upload", 400)
            # JSON endpoints never accept multipart; only the upload paths do.
            if multipart and path not in MULTIPART_PATHS:
                return error("not found", 404)

        response = await call_next(request)
        return secure(response)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_request: Request, exc: StarletteHTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "request failed"
        headers = dict(exc.headers) if exc.headers else None
        return error(message, exc.status_code, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_body(_request: Request, exc: RequestValidationError):
        errors = exc.errors()
        kinds = {str(item.get("type")) for item in errors}
        if kinds & {"json_invalid", "model_attributes_type", "dict_type"}:
            return error("bad json", 400)
        if not errors:
            return error("invalid request", 422)
        first = errors[0]
        where = ".".join(
            str(part) for part in first.get("loc", ()) if part != "body"
        )
        message = str(first.get("msg") or "invalid request")
        return error(f"{where}: {message}" if where else message, 422)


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


__all__ = [
    "BodyLimitMiddleware",
    "CSP",
    "MAX_JSON_BODY",
    "MAX_UPLOAD_BODY",
    "cfg_of",
    "ensure_single_worker",
    "error",
    "fail",
    "install",
    "reload_cfg",
    "router",
    "secure",
    "settings_mtime",
]
