"""Prompt construction. The contract: no answer without a source."""

from __future__ import annotations

from collections.abc import Sequence

NO_ANSWER = "The knowledge base has no information about this."

DASH = "\u2014"
ARROW = "\u203a"

SYSTEM = """You are an assistant over the user's personal knowledge base.

Rules:
- Answer only from the snippets provided below.
- Mark every claim with its source number in brackets: [1], [2].
- If the snippets do not answer the question, reply exactly: "The knowledge base has no information about this."
- Do not use outside knowledge, do not guess, do not pad.
- Be brief and answer in the language of the question.
"""


def build_context(hits: Sequence[dict]) -> str:
    return "\n\n".join(
        f"[{index}] {hit['path']} {ARROW} {hit['heading'] or DASH}\n{hit['text']}"
        for index, hit in enumerate(hits, start=1)
    )


def build_prompt(question: str, hits: Sequence[dict]) -> str:
    return f"Question: {question}\n\nSources:\n{build_context(hits)}"
