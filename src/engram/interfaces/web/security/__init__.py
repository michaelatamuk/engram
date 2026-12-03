"""Auth, Host, Origin/CSRF, rate limits, body caps and security headers.

The package is split by responsibility; this ``__init__`` re-exports every
name the old flat ``security`` module exposed, so callers and tests keep
using ``from .security import ...``.
"""

from __future__ import annotations

from .config import cfg_of, reload_cfg, settings_mtime
from .guard import ensure_single_worker, install
from .headers import CSP, error, fail, secure, unauthorized
from .limits import (
    MAX_JSON_BODY,
    MAX_UPLOAD_BODY,
    MULTIPART_PATHS,
    BodyLimitMiddleware,
)
from .net import MODEL_PATHS, client_ip, host_ok, origin_ok, rate_ok
from .probes import csrf, healthz, readyz, router

__all__ = [
    "BodyLimitMiddleware",
    "CSP",
    "MAX_JSON_BODY",
    "MAX_UPLOAD_BODY",
    "MODEL_PATHS",
    "MULTIPART_PATHS",
    "cfg_of",
    "client_ip",
    "csrf",
    "ensure_single_worker",
    "error",
    "fail",
    "healthz",
    "host_ok",
    "install",
    "origin_ok",
    "rate_ok",
    "readyz",
    "reload_cfg",
    "router",
    "secure",
    "settings_mtime",
    "unauthorized",
]
