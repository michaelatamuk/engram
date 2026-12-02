"""Hybrid retrieval: vectors + BM25, fused with reciprocal rank fusion.

Neither half is optional. Vectors miss exact names, ids and code; FTS misses
paraphrase. RRF needs no score calibration, which is why it beats naive
score blending here.
"""

from __future__ import annotations

import re
from array import array

from . import config, embed

_WORD = re.compile(r"\w+", re.UNICODE)

_CACHE: dict = {"stamp": None, "ids": [], "rows": []}


def _unpack(blob: bytes) -> list[float]:
    arr = array("f")
    arr.frombytes(blob)
    return arr.tolist()


def _all_vectors(conn):
    count, top = conn.execute(
        "SELECT COUNT(*), COALESCE(MAX(chunk_id), 0) FROM vectors"
    ).fetchone()
    stamp = (count, top)
    if _CACHE["stamp"] != stamp:
        rows = conn.execute("SELECT chunk_id, data FROM vectors ORDER BY chunk_id").fetchall()
        _CACHE["ids"] = [row[0] for row in rows]
        _CACHE["rows"] = [_unpack(row[1]) for row in rows]
        _CACHE["stamp"] = stamp
    return _CACHE["ids"], _CACHE["rows"]


def _fts_query(query: str) -> str:
    """Every token as a quoted phrase: never lets FTS5 syntax throw."""
    tokens = _WORD.findall(query)
    if not tokens:
        return '""'
    return " OR ".join(f'"{token}"' for token in tokens)


def _rrf(rankings: list[list[int]], k: int = 60) -> dict[int, float]:
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking):
            fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (k + rank + 1)
    return fused


def search(conn, query: str, k: int = 5, pool: int = 40, cfg=None) -> list[dict]:
    cfg = cfg or config.load()

    ids, rows = _all_vectors(conn)
    if rows:
        query_vec = embed.embed([query], cfg)[0]
        scores = embed.cosine(query_vec, rows)
        vector_rank = [
            chunk_id
            for chunk_id, _ in sorted(zip(ids, scores), key=lambda p: p[1], reverse=True)[:pool]
        ]
        vector_score = dict(zip(ids, scores))
    else:
        vector_rank, vector_score = [], {}

    fts_rows = conn.execute(
        "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? "
        "ORDER BY bm25(chunks_fts) LIMIT ?",
        (_fts_query(query), pool),
    ).fetchall()
    fts_rank = [row[0] for row in fts_rows]

    fused = _rrf([vector_rank, fts_rank])
    if not fused:
        return []

    best = sorted(fused, key=fused.get, reverse=True)[:pool]
    placeholders = ",".join("?" * len(best))
    records = conn.execute(
        f"""
        SELECT c.id, c.heading, c.text, f.path
        FROM chunks c
        JOIN files f ON f.id = c.file_id
        WHERE c.id IN ({placeholders})
        """,
        best,
    ).fetchall()

    by_id = {row["id"]: dict(row) for row in records}
    results = [by_id[chunk_id] for chunk_id in best if chunk_id in by_id]

    for item in results:
        item["rrf"] = round(fused[item["id"]], 5)
        item["cosine"] = round(vector_score.get(item["id"], 0.0), 4)
        body = item["text"]
        if item["heading"] and body.startswith(item["heading"]):
            body = body[len(item["heading"]):].lstrip()
        item["snippet"] = " ".join(body.split())[:280]

    return results[:k]
