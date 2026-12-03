"""Evaluation: load questions, run retrieval, compare with a baseline.

The baseline records the conditions it was measured under. Comparing across a
different model, dimension, chunk size or corpus is refused, because the
number would mean nothing.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import yaml

from ...config import Settings
from ...core.retrieval import metrics
from ...version import git_sha
from .search.hybrid import search

# git_sha is provenance, not a condition: it changes on every commit.
COMPARABLE = (
    "embed_backend",
    "embed_model",
    "embed_dim",
    "chunk_size",
    "chunk_overlap",
    "corpus_sha256",
    "pool",
    "k",
)


@dataclass(slots=True)
class Question:
    text: str
    expect: str
    tags: tuple[str, ...]


@dataclass(slots=True)
class Result:
    question: Question
    ranked: list[str]
    rank: int | None


def load_questions(path: Path) -> list[Question]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    questions: list[Question] = []
    for item in raw:
        questions.append(
            Question(
                text=item["q"],
                expect=item["expect"],
                tags=tuple(item.get("tags", ())),
            )
        )
    return questions


def corpus_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(path.rglob("*.md")):
        digest.update(str(file.relative_to(path)).replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(file.read_bytes().replace(b"\r\n", b"\n"))
        digest.update(b"\0")
    return digest.hexdigest()


def run(conn, cfg: Settings, questions: list[Question], k: int = 5) -> list[Result]:
    results: list[Result] = []
    for question in questions:
        hits = search(conn, cfg, question.text, k=max(k, 10))
        ranked = [hit["path"] for hit in hits]
        results.append(
            Result(
                question=question,
                ranked=ranked,
                rank=metrics.first_rank(ranked, question.expect),
            )
        )
    return results


def summarize(results: list[Result], k: int) -> dict[str, float]:
    return metrics.summarize(
        [result.ranked for result in results],
        [result.question.expect for result in results],
        k,
    )


def baseline_meta(cfg: Settings, corpus: Path, pool: int, k: int) -> dict:
    return {
        "embed_backend": cfg.embed_backend,
        "embed_model": cfg.embed_model,
        "embed_dim": cfg.embed_dim,
        "chunk_size": cfg.chunk_size,
        "chunk_overlap": cfg.chunk_overlap,
        "corpus_sha256": corpus_digest(corpus),
        "pool": pool,
        "k": k,
        "git_sha": git_sha(),
    }


def load_baseline(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_baseline(
    path: Path, meta: dict, summary: dict, results: list[Result]
) -> None:
    payload = {
        "meta": meta,
        "metrics": summary,
        "per_question": [
            {
                "q": result.question.text,
                "expect": result.question.expect,
                "rank": result.rank,
            }
            for result in results
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def differences(stored: dict, current: dict) -> list[str]:
    """Which comparable conditions changed since the baseline was recorded."""
    changed: list[str] = []
    for key in COMPARABLE:
        if stored.get(key) != current.get(key):
            changed.append(f"{key}: {stored.get(key)!r} -> {current.get(key)!r}")
    return changed
