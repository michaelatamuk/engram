"""Security headers and the JSON error shape every response uses."""

from __future__ import annotations

from typing import NoReturn

from fastapi import HTTPException, Response
from fastapi.responses import JSONResponse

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
