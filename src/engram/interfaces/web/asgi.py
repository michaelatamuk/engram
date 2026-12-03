"""The FastAPI application factory.

The HTTP policy lives in :mod:`security`, binary responses in :mod:`static`,
and the JSON surface in :mod:`routers`. This module only wires them together.
"""

from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import FastAPI, Request

from ... import __version__
from ...config import Settings
from . import routers, security, static, streaming, uploads

DIST_DIR = static.DIST_DIR


def create_app(cfg: Settings, static_dir: Path | None = None) -> FastAPI:
    """Build the ASGI application. One app per process; state carries the cfg."""
    app = FastAPI(
        title="engram",
        version=__version__,
        description="Local-first knowledge base with cited answers.",
        redirect_slashes=False,
    )
    app.state.cfg = cfg
    app.state.static_dir = (static_dir or DIST_DIR).resolve()
    app.state.csrf = secrets.token_urlsafe(24)
    app.state.settings_mtime = security.settings_mtime(cfg.home)

    security.install(app)

    app.include_router(security.router)
    app.include_router(streaming.router)
    app.include_router(uploads.router)
    for router in routers.ROUTERS:
        app.include_router(router)

    @app.get("/api/openapi.json", include_in_schema=False)
    async def api_openapi(request: Request) -> dict:
        return request.app.openapi()

    # Catch-alls must be registered last.
    static.register(app)
    return app


def serve(
    cfg: Settings | None = None,
    host: str = "127.0.0.1",
    port: int = 7843,
    open_browser: bool = False,
) -> None:
    """Compatibility entry point; the runner lives in :mod:`serve`."""
    from .serve import serve as run

    run(cfg, host, port, open_browser)


__all__ = ["DIST_DIR", "create_app", "serve"]
