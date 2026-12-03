"""Host, Origin/CSRF and per-client rate limiting."""

from __future__ import annotations

import threading
import time
from urllib.parse import urlparse

from fastapi import Request

from ....config import Settings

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
