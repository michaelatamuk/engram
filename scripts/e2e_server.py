"""A disposable vault and server for Playwright.

Run from the repository root; it prints nothing and serves on 7855.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

os.environ["ENGRAM_EMBED"] = "hash"
os.environ["ENGRAM_EMBED_DIM"] = "64"
os.environ["ENGRAM_LLM_BASE_URL"] = "http://127.0.0.1:9/v1"

home = Path(tempfile.mkdtemp(prefix="engram-e2e-"))
vault = home / "vault"
(vault / "notes").mkdir(parents=True)
(vault / "reading").mkdir(parents=True)

(vault / "notes" / "atlas.md").write_text(
    "---\ntags: [atlas]\n---\n# Atlas\n\nAtlas Search replaced the old index.\n",
    encoding="utf-8",
)
(vault / "reading" / "slow.md").write_text(
    "---\n"
    "url: https://example.com/slow\n"
    "title: Slow productivity\n"
    "author: Cal Newport\n"
    "saved: 2026-12-01T09:00:00+00:00\n"
    "status: reading\n"
    "---\n"
    "Do fewer things. Work at a natural pace. Obsess over quality.\n",
    encoding="utf-8",
)

from datetime import UTC, datetime

from engram import api, config  # noqa: E402
from engram.store import sqlite  # noqa: E402

cfg = config.load(home=home)
conn = sqlite.connect(cfg.db_path)
api.ingest(conn, cfg)
body = (vault / "reading" / "slow.md").read_text(encoding="utf-8").split("---\n", 2)[2]
quote = "Do fewer things. Work at a natural pace. Obsess over quality."
start = body.find(quote)
highlight = api.annotate(
    cfg, "reading/slow.md", quote, "One line.", start, start + len(quote)
)
api.add_review(cfg, highlight["id"])
conn.execute(
    "UPDATE reviews SET due = ?",
    (datetime.now(UTC).isoformat(timespec="seconds"),),
)
conn.commit()
conn.close()

from engram.interfaces.web.server import serve  # noqa: E402

try:
    serve(cfg, "127.0.0.1", 7855)
finally:
    shutil.rmtree(home, ignore_errors=True)
