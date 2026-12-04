"""A disposable vault and server for Playwright.

Run from the repository root; it prints nothing and serves on 7855.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

os.environ["ENGRAM_EMBED"] = "hash"
os.environ["ENGRAM_EMBED_DIM"] = "64"
os.environ["ENGRAM_LLM_BASE_URL"] = "http://127.0.0.1:9/v1"


def _minimal_pdf(lines: list[str]) -> bytes:
    """A one-page PDF with real text, for machines without pymupdf."""
    stream = "\n".join(
        f"BT /F1 16 Tf 72 {720 - index * 30} Td ({line}) Tj ET"
        for index, line in enumerate(lines)
    )
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
    ]
    payload = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(payload))
        payload += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(payload)
    payload += f"xref\n0 {len(objects) + 1}\n".encode("latin-1")
    payload += b"0000000000 65535 f \n"
    for offset in offsets:
        payload += f"{offset:010d} 00000 n \n".encode("latin-1")
    payload += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode("latin-1")
    return bytes(payload)


def _write_pdf(target: Path) -> None:
    """Use pymupdf when present; otherwise stay dependency-free."""
    text = [
        "Atlas Search replaced the old index.",
        "The quick brown fox jumps over the lazy dog.",
        "PDF.js draws this page on a canvas.",
    ]
    try:
        import pymupdf
    except ImportError:
        pymupdf = None  # type: ignore[assignment]

    if pymupdf is None or os.environ.get("ENGRAM_E2E_MINIMAL_PDF") == "1":
        target.write_bytes(_minimal_pdf(text))
        return

    document = pymupdf.open()
    page = document.new_page()
    for index, line in enumerate(text):
        page.insert_text((72, 120 + index * 32), line, fontsize=16)
    document.save(target)
    document.close()


home = Path(tempfile.mkdtemp(prefix="engram-e2e-"))
vault = home / "vault"
(vault / "notes").mkdir(parents=True)
(vault / "reading").mkdir(parents=True)
(vault / ".engram").mkdir(parents=True)
(vault / ".engram" / "properties.json").write_text(
    json.dumps(
        {
            "properties": [
                {
                    "name": "status",
                    "type": "select",
                    "scope": "",
                    "options": ["active", "done"],
                }
            ]
        }
    ),
    encoding="utf-8",
)
_write_pdf(vault / "reading" / "visual.pdf")

(vault / "notes" / "atlas.md").write_text(
    "---\ntags: [atlas]\nstatus: active\n---\n# Atlas\n\n"
    "Atlas Search replaced the old index.\n\n"
    "See [[reading/slow|Slow productivity]].\n\n"
    "![[reading/slow]]\n\n"
    "![[notes/missing]]\n\n"
    "A quotable paragraph. ^quote\n",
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

from engram import api, config  # noqa: E402
from engram.store import sqlite  # noqa: E402

cfg = config.load(home=home)
conn = sqlite.connect(cfg.db_path)
api.ingest(conn, cfg)
body = (vault / "reading" / "slow.md").read_text(encoding="utf-8").split("---\n", 2)[2]
quote = "Do fewer things. Work at a natural pace. Obsess over quality."
start = body.find(quote)
highlight = api.add_highlight(
    cfg, "reading/slow.md", quote, "One line.", start, start + len(quote)
)
api.add_review(cfg, highlight["id"])
conn.execute(
    "UPDATE reviews SET due = ?",
    (datetime.now(UTC).isoformat(timespec="seconds"),),
)
conn.commit()
conn.close()

from engram.interfaces.web.serve import serve  # noqa: E402

try:
    serve(cfg, "127.0.0.1", 7855)
finally:
    shutil.rmtree(home, ignore_errors=True)
