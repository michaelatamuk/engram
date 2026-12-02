"""Walk the vault, parse, chunk, embed, store."""

from __future__ import annotations

import hashlib
import math
import sys
from array import array
from pathlib import Path

from . import chunk, config, db, embed

SUPPORTED = {".md", ".markdown", ".txt", ".pdf", ".html", ".htm"}


def _read(path: Path) -> str:
    suffix = path.suffix.lower()

    if suffix in {".md", ".markdown", ".txt"}:
        return chunk.strip_front_matter(
            path.read_text(encoding="utf-8", errors="replace")
        )

    if suffix == ".pdf":
        try:
            import fitz  # pymupdf
        except ImportError:
            print(f"  skip {path.name}: pip install pymupdf", file=sys.stderr)
            return ""
        with fitz.open(path) as doc:
            return "\n\n".join(page.get_text() for page in doc)

    if suffix in {".html", ".htm"}:
        try:
            import trafilatura
        except ImportError:
            print(f"  skip {path.name}: pip install trafilatura", file=sys.stderr)
            return ""
        raw = path.read_text(encoding="utf-8", errors="replace")
        return trafilatura.extract(raw) or ""

    return ""


def _pack(vec: list[float]) -> bytes:
    return array("f", vec).tobytes()


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _drop_file(conn, file_id: int) -> None:
    ids = [row[0] for row in conn.execute(
        "SELECT id FROM chunks WHERE file_id = ?", (file_id,)
    )]
    for chunk_id in ids:
        conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
        conn.execute("DELETE FROM vectors WHERE chunk_id = ?", (chunk_id,))
    conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))


def _check_model(conn, cfg) -> None:
    stored = db.get_meta(conn, "embed_model")
    current = f"{cfg.embed_backend}:{cfg.embed_model}:{cfg.embed_dim}"
    if stored is None:
        db.set_meta(conn, "embed_model", current)
        return
    if stored != current:
        raise SystemExit(
            f"index was built with {stored!r}, config now says {current!r}.\n"
            "Run `engram ingest --reset` to rebuild."
        )


def ingest(conn, cfg=None, full: bool = False) -> dict[str, int]:
    cfg = cfg or config.load()
    _check_model(conn, cfg)

    counters = {"new": 0, "updated": 0, "unchanged": 0, "skipped": 0, "chunks": 0}
    vault = cfg.vault
    if not vault.exists():
        raise SystemExit(f"vault not found: {vault}")

    for path in sorted(vault.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED:
            continue

        rel = str(path.relative_to(vault)).replace("\\", "/")
        raw_bytes = path.read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        mtime = path.stat().st_mtime

        row = conn.execute("SELECT id, sha FROM files WHERE path = ?", (rel,)).fetchone()
        if row and row["sha"] == sha and not full:
            counters["unchanged"] += 1
            continue

        text = _read(path)
        pieces = chunk.split(text, cfg.chunk_size, cfg.chunk_overlap)
        if not pieces:
            counters["skipped"] += 1
            continue

        if row:
            file_id = row["id"]
            _drop_file(conn, file_id)
            conn.execute(
                "UPDATE files SET mtime = ?, sha = ? WHERE id = ?", (mtime, sha, file_id)
            )
            counters["updated"] += 1
        else:
            cursor = conn.execute(
                "INSERT INTO files(path, mtime, sha) VALUES (?, ?, ?)", (rel, mtime, sha)
            )
            file_id = cursor.lastrowid
            counters["new"] += 1

        vectors = embed.embed([piece.text for piece in pieces], cfg)

        for order, (piece, vector) in enumerate(zip(pieces, vectors)):
            cursor = conn.execute(
                "INSERT INTO chunks(file_id, ord, heading, text) VALUES (?, ?, ?, ?)",
                (file_id, order, piece.heading, piece.text),
            )
            chunk_id = cursor.lastrowid
            conn.execute(
                "INSERT INTO chunks_fts(rowid, text, heading) VALUES (?, ?, ?)",
                (chunk_id, piece.text, piece.heading),
            )
            conn.execute(
                "INSERT INTO vectors(chunk_id, dim, data) VALUES (?, ?, ?)",
                (chunk_id, len(vector), _pack(_normalize(vector))),
            )
            counters["chunks"] += 1

        print(f"  + {rel} ({len(pieces)} chunks)")

    conn.commit()
    return counters
