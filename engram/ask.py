"""Retrieve, then answer with citations.

The contract: no answer without a source. If retrieval is empty, say so —
a confident wrong answer is worse than an honest miss.
"""

from __future__ import annotations

from . import config, llm
from .search import search

SYSTEM = """You are an assistant over the user's personal knowledge base.

Rules:
- Answer only from the snippets provided below.
- Mark every claim with its source number in brackets: [1], [2].
- If the snippets do not answer the question, reply exactly: "The knowledge base has no information about this."
- Do not use outside knowledge, do not guess, do not pad.
- Be brief and answer in the language of the question.
"""


def ask(conn, question: str, k: int = 6, cfg: config.Settings | None = None) -> dict:
    cfg = cfg or config.load()
    hits = search(conn, question, k=k, cfg=cfg)

    if not hits:
        return {"answer": "The knowledge base has no information about this.", "sources": []}

    context = "\n\n".join(
        f"[{index}] {hit['path']} › {hit['heading'] or '—'}\n{hit['text']}"
        for index, hit in enumerate(hits, start=1)
    )
    answer = llm.chat(SYSTEM, f"Question: {question}\n\nSources:\n{context}", cfg)

    return {
        "answer": answer,
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "cosine": hit["cosine"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }
