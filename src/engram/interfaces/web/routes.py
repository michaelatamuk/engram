"""JSON API surface, independent of the HTTP plumbing around it."""

from __future__ import annotations

from contextlib import closing
from urllib.parse import parse_qs

from ... import api
from ...config import Settings
from ...store import sqlite


def get(cfg: Settings, path: str, query: str) -> tuple[int, object]:
    if path == "/api/stats":
        with closing(sqlite.connect(cfg.db_path)) as conn:
            return 200, api.stats(conn, cfg)

    if path == "/api/search":
        question = (parse_qs(query).get("q") or [""])[0].strip()
        if not question:
            return 200, {"items": []}
        with closing(sqlite.connect(cfg.db_path)) as conn:
            try:
                hits = api.search(conn, cfg, question, k=8)
            except RuntimeError as exc:
                return 200, {"items": [], "error": str(exc)}
        for hit in hits:
            hit["text"] = hit["text"][:2000]
        return 200, {"items": hits}

    return 404, {"error": "not found"}


def post(cfg: Settings, path: str, body: dict) -> tuple[int, object]:
    if path == "/api/ask":
        question = (body.get("q") or "").strip()
        if not question:
            return 400, {"error": "empty question"}
        with closing(sqlite.connect(cfg.db_path)) as conn:
            try:
                return 200, api.answer(conn, cfg, question)
            except RuntimeError as exc:
                return 200, {"error": str(exc)}

    return 404, {"error": "not found"}
