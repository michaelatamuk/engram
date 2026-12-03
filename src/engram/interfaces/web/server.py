"""Compatibility entry point: the web UI now runs on the FastAPI transport."""

from __future__ import annotations

from .asgi import DIST_DIR, create_app, serve

__all__ = ["DIST_DIR", "create_app", "serve"]
