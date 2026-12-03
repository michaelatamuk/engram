"""Reranking backends: fake, cross-encoder and listwise LLM."""

from __future__ import annotations

import re
from functools import lru_cache

from ...config import Settings
from ...log import get
from ..llm.chat import chat

log = get("providers.rerank")

_WORD = re.compile(r"\w+", re.UNICODE)
_SCORE_LINE = re.compile(r"^\s*(\d+)\s*[:.)-]\s*(\d+(?:\.\d+)?)\s*$", re.MULTILINE)

PROMPT = """Score how well each passage answers the question, from 0 to 10.

Reply with one line per passage and nothing else, in this exact format:
1: 7
2: 2

A high score means the passage alone would let someone answer the question."""


def fake(query: str, hits: list[dict]) -> list[dict]:
    terms = set(_WORD.findall(query.lower())) or {""}
    for hit in hits:
        words = set(_WORD.findall(hit["text"].lower()))
        hit["rerank"] = round(len(terms & words) / len(terms), 4)
    return sorted(hits, key=lambda hit: hit["rerank"], reverse=True)


@lru_cache(maxsize=2)
def _cross_encoder_model(name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(name)


def cross_encoder(query: str, hits: list[dict], cfg: Settings) -> list[dict]:
    model = _cross_encoder_model(cfg.rerank_model)
    scores = model.predict([(query, hit["text"]) for hit in hits])
    for hit, score in zip(hits, scores, strict=True):
        hit["rerank"] = round(float(score), 4)
    return sorted(hits, key=lambda hit: hit["rerank"], reverse=True)


def llm(query: str, hits: list[dict], cfg: Settings) -> list[dict]:
    listing = "\n\n".join(
        f"[{index}]\n{hit['text'][:800]}" for index, hit in enumerate(hits, start=1)
    )
    answer = chat(
        "You rank search results. Follow the output format exactly.",
        f"{PROMPT}\n\nQuestion: {query}\n\nPassages:\n{listing}",
        cfg,
        purpose="rerank",
    )
    scores = {
        int(number) - 1: float(value)
        for number, value in _SCORE_LINE.findall(answer)
    }
    if not scores:
        log.warning("reranker returned no parsable scores")
        return hits

    for index, hit in enumerate(hits):
        hit["rerank"] = scores.get(index, 0.0)
    return sorted(hits, key=lambda hit: hit["rerank"], reverse=True)
