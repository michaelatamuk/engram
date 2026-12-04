"""HTTP transport, bearer auth and per-agent MCP scopes."""

from __future__ import annotations

import os
import secrets
import time
from collections import defaultdict

from .. import api, config
from .mcp import (
    _CURRENT_AGENT,
    _CURRENT_FACT_SCOPES,
    _CURRENT_SCOPES,
    build_server,
)


def _token_ok(value: str, token: str) -> bool:
    presented = (value or "").strip()
    if presented.lower().startswith("bearer "):
        presented = presented[7:].strip()
    return bool(token) and secrets.compare_digest(presented, token)


class _Guard:
    """Bearer auth, scopes, Host check and a rate limit for HTTP MCP."""

    def __init__(
        self,
        app,
        token: str,
        server_scopes: set[str],
        limit: int = 120,
        cfg=None,
    ):
        self.app = app
        self.token = token
        self.server_scopes = server_scopes
        self.limit = max(limit, 1)
        self.daily_limit = max(
            int(os.getenv("ENGRAM_MCP_DAILY_CALLS", "500")), 1
        )
        self.cfg = cfg or config.load()
        self.hits: dict[str, list[float]] = defaultdict(list)

    def _identity(
        self, presented: str
    ) -> tuple[str, set[str], set[str]] | None:
        if self.token and _token_ok(presented, self.token):
            return "shared", set(self.server_scopes), {"*"}
        value = (presented or "").strip()
        if value.lower().startswith("bearer "):
            value = value[7:].strip()
        try:
            record = api.resolve_token(self.cfg, value)
        except Exception:
            return None
        if record is None:
            return None
        return (
            record["name"],
            set(record["scopes"]) & self.server_scopes,
            set(record["fact_scopes"]),
        )

    def _scopes(self, presented: str) -> set[str] | None:
        identity = self._identity(presented)
        return identity[1] if identity else None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        from starlette.responses import JSONResponse

        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        presented = headers.get("authorization", "") or headers.get(
            "x-engram-token", ""
        )
        identity = self._identity(presented)
        if not identity or "read" not in identity[1]:
            await JSONResponse({"error": "unauthorized"}, status_code=401)(
                scope, receive, send
            )
            return
        agent, scopes, fact_scopes = identity

        from .web.security.net import host_ok

        if not host_ok(self.cfg, headers.get("host")):
            await JSONResponse({"error": "host not allowed"}, status_code=421)(
                scope, receive, send
            )
            return

        client = scope.get("client")
        ip = client[0] if client else "unknown"
        if os.getenv("ENGRAM_TRUST_PROXY") == "1":
            ip = headers.get("x-forwarded-for", "").split(",")[0].strip() or ip
        now = time.monotonic()
        recent = [stamp for stamp in self.hits[ip] if now - stamp < 60]
        if len(recent) >= self.limit:
            await JSONResponse(
                {"error": "too many requests"},
                status_code=429,
                headers={"Retry-After": "60"},
            )(scope, receive, send)
            return
        recent.append(now)
        self.hits[ip] = recent
        try:
            calls = api.bump_mcp_call(self.cfg, agent)
        except Exception:
            calls = 0
        if calls > self.daily_limit:
            await JSONResponse(
                {"error": "daily call budget exhausted"},
                status_code=429,
                headers={"Retry-After": "3600"},
            )(scope, receive, send)
            return
        token = _CURRENT_SCOPES.set(frozenset(scopes))
        agent_token = _CURRENT_AGENT.set(agent)
        fact_token = _CURRENT_FACT_SCOPES.set(frozenset(fact_scopes))
        try:
            await self.app(scope, receive, send)
        finally:
            _CURRENT_FACT_SCOPES.reset(fact_token)
            _CURRENT_AGENT.reset(agent_token)
            _CURRENT_SCOPES.reset(token)


def _transport_security():
    """Allow the configured public hosts inside the MCP transport too."""
    hosts = [
        item.strip()
        for item in os.getenv("ENGRAM_ALLOWED_HOSTS", "").split(",")
        if item.strip()
    ]
    if not hosts:
        return None
    try:
        from mcp.server.transport_security import TransportSecuritySettings

        return TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[f"{item}:*" for item in hosts],
        )
    except ImportError:
        return None


def serve_http(host: str = "127.0.0.1", port: int = 7867) -> None:
    token = (
        os.getenv("ENGRAM_MCP_TOKEN", "").strip()
        or os.getenv("ENGRAM_TOKEN", "").strip()
    )
    scopes = {
        item.strip()
        for item in os.getenv("ENGRAM_MCP_SCOPES", "read,propose").split(",")
        if item.strip()
    }
    if "read" not in scopes:
        raise RuntimeError("ENGRAM_MCP_SCOPES must include read")
    if not token:
        cfg = config.load()
        tokens = api.list_tokens(cfg)
        if not any(not item["revoked"] for item in tokens):
            raise RuntimeError(
                "set ENGRAM_MCP_TOKEN or create one with "
                "`engram mcp token create --name agent`"
            )

    import uvicorn

    mcp = build_server(
        allow_write=False, transport="http", scopes=scopes
    )
    security = _transport_security()
    try:
        app = mcp.streamable_http_app(
            host=host, transport_security=security
        )
    except TypeError:
        app = mcp.streamable_http_app()
    limit = int(os.getenv("ENGRAM_MCP_RATE_LIMIT", "120"))
    uvicorn.run(
        _Guard(
            app, token=token, server_scopes=scopes, limit=limit
        ),
        host=host,
        port=port,
        log_level="info",
    )
