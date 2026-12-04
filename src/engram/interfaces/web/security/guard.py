"""The auth/CSRF/rate-limit middleware and the JSON exception handlers."""

from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from ....application.knowledge import calendar_feed
from .. import auth
from .config import reload_cfg
from .headers import error, secure, unauthorized
from .limits import (
    MAX_JSON_BODY,
    MAX_UPLOAD_BODY,
    MULTIPART_PATHS,
    BodyLimitMiddleware,
    _body_too_large_message,
)
from .net import client_ip, host_ok, origin_ok, rate_ok

_OPEN_PATHS = {"/healthz", "/readyz"}
_PUBLIC_SHARE_PREFIX = "/s/"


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
            allowed = auth.check(
                request.headers.get("authorization", ""), cfg_now.token
            )
            if (
                not allowed
                and method == "GET"
                and path == calendar_feed.PATH
            ):
                allowed = calendar_feed.check_calendar_feed(
                    cfg_now, request.query_params.get("token", "")
                )
            if (
                not allowed
                and method == "GET"
                and path.startswith(_PUBLIC_SHARE_PREFIX)
            ):
                allowed = True
            if not allowed:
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
