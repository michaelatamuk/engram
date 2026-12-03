"""Retrieval benchmark: build a synthetic index and time the query path.

    python scripts/bench.py --chunks 10000

Reports build time and p50/p95 latency for embedding and search separately.
Reference machine for the numbers in docs/retrieval.md: 4 cores, 16 GB,
warm cache, hash embeddings.
"""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core import simhash
from engram.providers import embeddings
from engram.store import sqlite, vectors
from engram.store.sqlite import catalog as catalog_store

WORDS = [
    "storage", "policy", "incident", "queue", "backup", "rotation", "pricing",
    "onboarding", "telemetry", "notion", "filters", "citations", "fallback",
    "graph", "sync", "retention", "budget", "accessibility", "language",
    "pdf", "entities", "digest", "tests", "release", "docs",
]


def _passage(index: int) -> str:
    first = WORDS[index % len(WORDS)]
    second = WORDS[(index * 7) % len(WORDS)]
    return (
        f"Passage {index} discusses {first} and {second}. "
        f"It records decision number {index} with its trade-offs and owners."
    )


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(len(ordered) * fraction))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser(prog="engram-bench")
    parser.add_argument("--chunks", type=int, default=10_000)
    parser.add_argument("--dim", type=int, default=256)
    parser.add_argument("--queries", type=int, default=50)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "index.db",
            embed_backend="hash",
            embed_dim=args.dim,
            chunk_size=400,
            chunk_overlap=80,
            min_score=None,
            rerank=False,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        cfg.vault.mkdir()
        conn = sqlite.connect(cfg.db_path)
        try:
            started = time.perf_counter()
            conn.execute("BEGIN")
            file_id, _ = catalog_store.save_file(conn, "bench.md", 0.0, "sha")
            for index in range(args.chunks):
                text = _passage(index)
                vector = embeddings.hash_embed([text], args.dim)[0]
                chunk_id = catalog_store.add_chunk(
                    conn,
                    file_id,
                    index,
                    "Bench",
                    text,
                    simhash.to_signed(simhash.simhash(text)),
                )
                catalog_store.put_vector(conn, chunk_id, args.dim, vectors.pack(vector))
            conn.commit()
            build_seconds = time.perf_counter() - started

            # Warm the vector cache before measuring.
            api.search(conn, cfg, "storage policy", k=5)

            embed_times: list[float] = []
            search_times: list[float] = []

            for index in range(args.queries):
                question = (
                    f"{WORDS[index % len(WORDS)]} {WORDS[(index * 3) % len(WORDS)]}"
                )

                started = time.perf_counter()
                embeddings.hash_embed([question], args.dim)
                embed_times.append((time.perf_counter() - started) * 1000)

                started = time.perf_counter()
                api.search(conn, cfg, question, k=5)
                search_times.append((time.perf_counter() - started) * 1000)
        finally:
            conn.close()

    report = {
        "chunks": args.chunks,
        "dim": args.dim,
        "build_seconds": round(build_seconds, 2),
        "embed_ms_p50": round(statistics.median(embed_times), 2),
        "embed_ms_p95": round(_percentile(embed_times, 0.95), 2),
        "search_ms_p50": round(statistics.median(search_times), 2),
        "search_ms_p95": round(_percentile(search_times, 0.95), 2),
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"chunks            {report['chunks']}")
        print(f"dimensions        {report['dim']}")
        print(f"build             {report['build_seconds']} s")
        print(f"embed p50/p95     {report['embed_ms_p50']} / {report['embed_ms_p95']} ms")
        print(f"search p50/p95    {report['search_ms_p50']} / {report['search_ms_p95']} ms")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
