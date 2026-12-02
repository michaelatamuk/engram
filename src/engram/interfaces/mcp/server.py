"""MCP server: expose the vault to any MCP client."""

from __future__ import annotations

from ... import api, config
from ...store import sqlite


def build_server():
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("engram")
    cfg = config.load()

    def connection():
        return sqlite.connect(cfg.db_path)

    def _resolve(path: str):
        target = (cfg.vault / path).resolve()
        if target != cfg.vault and cfg.vault not in target.parents:
            raise ValueError("path is outside the vault")
        return target

    @mcp.tool()
    def search_notes(query: str, k: int = 5) -> list[dict]:
        """Hybrid search (vectors + BM25) over the personal knowledge base."""
        hits = api.search(connection(), cfg, query, k=k)
        return [
            {"path": hit["path"], "heading": hit["heading"], "text": hit["text"][:1500]}
            for hit in hits
        ]

    @mcp.tool()
    def ask_notes(question: str) -> dict:
        """Answer a question using only the vault, with numbered citations."""
        return api.answer(connection(), cfg, question)

    @mcp.tool()
    def read_note(path: str) -> str:
        """Read one note by its vault-relative path."""
        return _resolve(path).read_text(encoding="utf-8")

    @mcp.tool()
    def write_note(path: str, content: str) -> str:
        """Create or overwrite a note. Run `engram ingest` to index it."""
        target = _resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"written: {path}"

    return mcp


def serve() -> None:
    build_server().run()


if __name__ == "__main__":
    serve()
