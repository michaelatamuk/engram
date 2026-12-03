"""Static asset lookup, content types and the missing-client page."""

from __future__ import annotations

from pathlib import Path

from fastapi import Response

from ..security import secure

MISSING_UI = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>engram</title>
<style>body{font:15px/1.6 system-ui;margin:0;background:#F7F5EF;color:#1A1A1A}
main{max-width:560px;margin:12vh auto;padding:0 24px}
code{background:#EDE9E1;padding:2px 6px;border-radius:4px}</style>
</head><body><main>
<h1>engram</h1>
<p>The web client is not built yet.</p>
<p>Run <code>npm --prefix web install &amp;&amp; npm --prefix web run build</code>,
then reload.</p>
<p>Everything else works already: <code>engram find</code>,
<code>engram ask</code>, MCP.</p>
</main></body></html>
"""

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".zip": "application/zip",
}


def file_response(root: Path, name: str) -> Response | None:
    """Serve any file under the static root, including nested folders."""
    target = (root / name).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    ctype = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
    return secure(Response(target.read_bytes(), media_type=ctype))


def index_response(static_dir: Path) -> Response:
    found = file_response(static_dir, "index.html")
    if found is not None:
        return found
    return secure(Response(MISSING_UI, media_type="text/html; charset=utf-8"))
