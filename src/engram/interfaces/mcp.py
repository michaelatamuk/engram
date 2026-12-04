"""MCP server: stdio locally, read-only HTTP for remote agents."""

from __future__ import annotations

import time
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
_CURRENT_FACT_SCOPES: ContextVar[frozenset[str]] = ContextVar(
    "engram_mcp_fact_scopes", default=frozenset({"*"})
)


def _require(scope: str) -> None:
    if scope not in _CURRENT_SCOPES.get():
        raise PermissionError(f"MCP token is missing the {scope} scope")


def _require_fact(scope: str) -> None:
    allowed = _CURRENT_FACT_SCOPES.get()
    if "*" not in allowed and scope not in allowed:
        raise PermissionError(f"MCP token cannot access fact scope {scope}")


def _fact_scope() -> str:
    allowed = _CURRENT_FACT_SCOPES.get()
    if "*" in allowed:
        return "user"
    return "user" if "user" in allowed else sorted(allowed)[0]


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
            "fact_scopes": sorted(_CURRENT_FACT_SCOPES.get()),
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
        wanted = scope.strip()
        if wanted:
            _require_fact(wanted)
        facts = api.recall_facts(
            connection(),
            cfg,
            query,
            limit=max(limit * 5, 50),
            scope=wanted,
        )
        allowed = _CURRENT_FACT_SCOPES.get()
        if "*" not in allowed:
            facts = [item for item in facts if item["scope"] in allowed]
        return facts[:limit]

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
            chosen = scope.strip() or _fact_scope()
            _require_fact(chosen)
            if allow_write:
                return api.remember_fact(
                    cfg,
                    text,
                    key=key or None,
                    subject=subject,
                    remind=remind or None,
                    expires=expires or None,
                    scope=chosen,
                )
            _require("propose")
            return api.propose_memory(
                cfg,
                text,
                key=key,
                subject=subject,
                remind=remind,
                expires=expires,
                scope=chosen,
            )

    if "propose" in scopes:

        @mcp.tool()
        @audit
        def propose_forget_memory(key: str, reason: str = "") -> dict:
            """Queue forgetting a personal fact for human approval."""
            _require("propose")
            fact = api.why_fact(cfg, key)
            _require_fact(str(fact["scope"]))
            return api.propose_memory_forget(cfg, key, reason)

    if allow_write and "write" in scopes:

        @mcp.tool()
        @audit
        def write_note(path: str, content: str) -> str:
            """Create or overwrite a note through the single write path."""
            result = api.write_note(cfg, path, content)
            return f"written: {result['path']} ({result['sha'][:12]})"

    return mcp


def serve() -> None:
    build_server().run()


if __name__ == "__main__":
    serve()
