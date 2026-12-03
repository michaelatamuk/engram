"""Reranking: reorder the strongest candidates with a slower, better judge.

Backends: ``off``, ``fake`` (deterministic lexical overlap, offline),
``cross-encoder`` (optional sentence-transformers) and ``llm`` (listwise,
uses the configured chat model).
"""

from __future__ import annotations

import re
from functools import lru_cache

from ..config import Settings
from ..log import get
from . import llm

log = get("providers.rerank")

_WORD = re.compile(r"\w+", re.UNICODE)
_SCORE_LINE = re.compile(r"^\s*(\d+)\s*[:.)-]\s*(\d+(?:\.\d+)?)\s*$", re.MULTILINE)

PROMPT = """Score how well each passage answers the question, from 0 to 10.

Reply with one line per passage and nothing else, in this exact format:
1: 7
2: 2

A high score means the passage alone would let someone answer the question."""


def rerank(query: str, hits: list[dict], cfg: Settings) -> list[dict]:
    if not cfg.rerank or cfg.rerank_backend == "off" or len(hits) < 2:
        return hits

    try:
        if cfg.rerank_backend == "fake":
            return _fake(query, hits)
        if cfg.rerank_backend == "cross-encoder":
            return _cross_encoder(query, hits, cfg)
        if cfg.rerank_backend == "llm":
            return _llm(query, hits, cfg)
    except Exception as exc:  # noqa: BLE001 - reranking must never break search
        log.warning("rerank failed (%s), keeping fused order", exc)

    return hits


def _fake(query: str, hits: list[dict]) -> list[dict]:
    terms = set(_WORD.findall(query.lower())) or {""}
    for hit in hits:
        words = set(_WORD.findall(hit["text"].lower()))
        hit["rerank"] = round(len(terms & words) / len(terms), 4)
    return sorted(hits, key=lambda hit: hit["rerank"], reverse=True)


@lru_cache(maxsize=2)
def _cross_encoder_model(name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(name)


def _cross_encoder(query: str, hits: list[dict], cfg: Settings) -> list[dict]:
    model = _cross_encoder_model(cfg.rerank_model)
    scores = model.predict([(query, hit["text"]) for hit in hits])
    for hit, score in zip(hits, scores, strict=True):
        hit["rerank"] = round(float(score), 4)
    return sorted(hits, key=lambda hit: hit["rerank"], reverse=True)


def _llm(query: str, hits: list[dict], cfg: Settings) -> list[dict]:
    listing = "\n\n".join(
        f"[{index}]\n{hit['text'][:800]}" for index, hit in enumerate(hits, start=1)
    )
    answer = llm.chat(
        "You rank search results. Follow the output format exactly.",
        f"{PROMPT}\n\nQuestion: {query}\n\nPassages:\n{listing}",
        cfg,
        purpose="rerank",
    )
    scores = {int(number) - 1: float(value) for number, value in _SCORE_LINE.findall(answer)}
    if not scores:
        log.warning("reranker returned no parsable scores")
        return hits

    for index, hit in enumerate(hits):
        hit["rerank"] = scores.get(index, 0.0)
    return sorted(hits, key=lambda hit: hit["rerank"], reverse=True)
