"""MCP server: expose the vault to any MCP client (Claude, OpenCode, ...).

Point a client at this file:

  {"mcpServers": {"engram": {"command": "python", "args": ["<path>/mcp_server.py"]}}}
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from engram import ask as ask_mod  # noqa: E402
from engram import config, db  # noqa: E402
from engram.search import search  # noqa: E402

mcp = FastMCP("engram")
_conn = None


def _conn():
    global _conn
    if _conn is None:
        _conn = db.connect()
    return _conn


@mcp.tool()
def search_notes(query: str, k: int = 5) -> list[dict]:
    """Hybrid search (vectors + BM25) over the personal knowledge base."""
    hits = search(_conn(), query, k=k)
    return [
        {"path": hit["path"], "heading": hit["heading"], "text": hit["text"][:1500]}
        for hit in hits
    ]


@mcp.tool()
def ask_notes(question: str) -> dict:
    """Answer a question using only the vault, with numbered citations."""
    return ask_mod.ask(_conn(), question)


@mcp.tool()
def read_note(path: str) -> str:
    """Read one note by its vault-relative path."""
    vault = config.load().vault
    target = (vault / path).resolve()
    if target != vault and vault not in target.parents:
        raise ValueError("path is outside the vault")
    return target.read_text(encoding="utf-8")


@mcp.tool()
def write_note(path: str, content: str) -> str:
    """Create or overwrite a note. Run `engram ingest` to index it."""
    vault = config.load().vault
    target = (vault / path).resolve()
    if target != vault and vault not in target.parents:
        raise ValueError("path is outside the vault")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"written: {path}"


def serve() -> None:
    mcp.run()


if __name__ == "__main__":
    serve()
