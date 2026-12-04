"""MCP server: stdio locally, read-only HTTP for remote agents."""

from __future__ import annotations

import os
import secrets
import time
from collections import defaultdict
from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps

from .. import api, config
from ..store import sqlite

_CURRENT_SCOPES: ContextVar[frozenset[str]] = ContextVar(
    "engram_mcp_scopes",
    default=frozenset({"read", "propose", "write"}),
)
_CURRENT_AGENT: ContextVar[str] = ContextVar(
    "engram_mcp_agent", default="stdio"
)


def _require(scope: str) -> None:
    if scope not in _CURRENT_SCOPES.get():
        raise PermissionError(f"MCP token is missing the {scope} scope")


def _new_server():
    """Use mcp 2.x when present, keep the 1.x FastMCP API working."""
    try:
        from mcp.server.mcpserver import MCPServer

        return MCPServer("engram")
    except ImportError:
        from mcp.server.fastmcp import FastMCP

        return FastMCP("engram")


def _audit(
    transport: str, tool: str, ok: bool, started: float, error: str = ""
) -> None:
    """Record a tool call without letting an audit failure break the tool."""
    try:
        cfg = config.load()
        conn = sqlite.connect(cfg.db_path)
        try:
            api._record_event(
                conn,
                "mcp.tool",
                tool,
                {
                    "transport": transport,
                    "agent": _CURRENT_AGENT.get(),
                    "ok": ok,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    "error": error[:200],
                },
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - auditing is best effort
        return


def _audited(transport: str) -> Callable:
    def decorate(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            started = time.perf_counter()
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                _audit(transport, fn.__name__, False, started, type(exc).__name__)
                raise
            _audit(transport, fn.__name__, True, started)
            return result

        return wrapper

    return decorate


def build_server(
    allow_write: bool = True,
    transport: str = "stdio",
    scopes: set[str] | None = None,
):
    mcp = _new_server()
    cfg = config.load()
    audit = _audited(transport)
    if scopes is None:
        scopes = {"read", "propose"} | ({"write"} if allow_write else set())

    def connection():
        return sqlite.connect(cfg.db_path)

    def _resolve(path: str):
        target = (cfg.vault / path).resolve()
        if target != cfg.vault and cfg.vault not in target.parents:
            raise ValueError("path is outside the vault")
        return target

    @mcp.tool()
    @audit
    def platform_contract() -> dict:
        """Return the versioned MCP contract and this server's mode."""
        current = set(_CURRENT_SCOPES.get()) & set(scopes)
        tools = ["search_notes", "ask_notes", "read_note", "recall_memory"]
        if "propose" in current:
            tools.extend(
                ["propose_note", "remember_memory", "propose_forget_memory"]
            )
        tools.append("platform_contract")
        if allow_write and "write" in current:
            tools.append("write_note")
        return {
            "version": "1",
            "transport": transport,
            "mode": "local-write" if allow_write else "read-only",
            "agent": _CURRENT_AGENT.get(),
            "scopes": sorted(current),
            "tools": tools,
            "approval": "Settings → Proposals",
        }

    @mcp.tool()
    @audit
    def search_notes(query: str, k: int = 5) -> list[dict]:
        """Hybrid search (vectors + BM25) over the personal knowledge base."""
        hits = api.search(connection(), cfg, query, k=k)
        return [
            {
                "path": hit["path"],
                "heading": hit["heading"],
                "text": hit["text"][:1500],
            }
            for hit in hits
        ]

    @mcp.tool()
    @audit
    def ask_notes(question: str) -> dict:
        """Answer a question using only the vault, with numbered citations."""
        return api.answer(connection(), cfg, question)

    @mcp.tool()
    @audit
    def read_note(path: str) -> str:
        """Read one note by its vault-relative path."""
        return _resolve(path).read_text(encoding="utf-8")

    @mcp.tool()
    @audit
    def recall_memory(
        query: str = "", limit: int = 10, scope: str = ""
    ) -> list[dict]:
        """Recall personal facts by text and optional scope."""
        return api.recall_facts(
            connection(), cfg, query, limit=limit, scope=scope
        )

    if "propose" in scopes:

        @mcp.tool()
        @audit
        def propose_note(path: str, content: str, reason: str = "") -> dict:
            """Queue a note write for a human to approve in the web UI."""
            _require("propose")
            return api.propose_write(cfg, path, content, reason)

    if "propose" in scopes or allow_write:

        @mcp.tool()
        @audit
        def remember_memory(
            text: str,
            key: str = "",
            subject: str = "me",
            remind: str = "",
            expires: str = "",
            scope: str = "",
        ) -> dict:
            """Remember a fact locally or queue it for approval over HTTP."""
            if allow_write:
                return api.remember_fact(
                    cfg,
                    text,
                    key=key or None,
                    subject=subject,
                    remind=remind or None,
                    expires=expires or None,
                    scope=scope or None,
                )
            _require("propose")
            return api.propose_memory(
                cfg,
                text,
                key=key,
                subject=subject,
                remind=remind,
                expires=expires,
                scope=scope,
            )

    if "propose" in scopes:

        @mcp.tool()
        @audit
        def propose_forget_memory(key: str, reason: str = "") -> dict:
            """Queue forgetting a personal fact for human approval."""
            _require("propose")
            return api.propose_memory_forget(cfg, key, reason)

    if allow_write and "write" in scopes:

        @mcp.tool()
        @audit
        def write_note(path: str, content: str) -> str:
            """Create or overwrite a note through the single write path."""
            result = api.write_note(cfg, path, content)
            return f"written: {result['path']} ({result['sha'][:12]})"

    return mcp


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
        self.cfg = cfg or config.load()
        self.hits: dict[str, list[float]] = defaultdict(list)

    def _identity(self, presented: str) -> tuple[str, set[str]] | None:
        if self.token and _token_ok(presented, self.token):
            return "shared", set(self.server_scopes)
        value = (presented or "").strip()
        if value.lower().startswith("bearer "):
            value = value[7:].strip()
        try:
            record = api.resolve_token(self.cfg, value)
        except Exception:
            return None
        if record is None:
            return None
        return record["name"], set(record["scopes"]) & self.server_scopes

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
        agent, scopes = identity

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
        token = _CURRENT_SCOPES.set(frozenset(scopes))
        agent_token = _CURRENT_AGENT.set(agent)
        try:
            await self.app(scope, receive, send)
        finally:
            _CURRENT_AGENT.reset(agent_token)
            _CURRENT_SCOPES.reset(token)


def serve() -> None:
    build_server().run()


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


if __name__ == "__main__":
    serve()
