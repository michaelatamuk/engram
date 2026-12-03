"""Local web UI: a stdlib HTTP server, static files and the JSON API."""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
import webbrowser
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, quote, urlparse

from ... import api
from ...config import Settings
from ...config import load as load_config
from ...settings_registry import RESTART_FIELDS, settings_file
from ...store import sqlite
from . import auth, routes

STATIC_DIR = Path(__file__).with_name("static")
DIST_DIR = Path(__file__).with_name("dist")

# Answer streams are cheap to start and expensive to hold; cap them.
_STREAMS = threading.BoundedSemaphore(4)
MAX_JSON_BODY = 2 * 1024 * 1024
MODEL_PATHS = {
    "/api/ask",
    "/api/ask/stream",
    "/api/verify",
    "/api/extract",
    "/api/search",
    "/api/capture/url",
    "/api/transcribe",
    "/api/settings/test",
}
_RATE_LOCK = threading.Lock()
_RATE: dict[str, list[float]] = {}

CSP = (
    "default-src 'self'; "
    "img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "manifest-src 'self'; "
    "worker-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)


def _default_root() -> Path:
    """The built client when present; the classic page otherwise."""
    if (DIST_DIR / "index.html").is_file():
        return DIST_DIR
    return STATIC_DIR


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


class EngramServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, address, handler, cfg: Settings, static_dir: Path | None = None):
        super().__init__(address, handler)
        self.cfg = cfg
        self.static_dir = (static_dir or _default_root()).resolve()
        self.csrf = secrets.token_urlsafe(24)
        path = settings_file(cfg.home)
        self.settings_mtime = path.stat().st_mtime if path.is_file() else 0.0


class Handler(BaseHTTPRequestHandler):
    server_version = "engram"
    protocol_version = "HTTP/1.1"

    @property
    def _srv(self) -> EngramServer:
        return cast(EngramServer, self.server)

    def _cfg(self) -> Settings:
        """Reload when the file changed; keep startup-only values frozen."""
        srv = self._srv
        path = settings_file(srv.cfg.home)
        mtime = path.stat().st_mtime if path.is_file() else 0.0
        if mtime == srv.settings_mtime:
            return srv.cfg

        try:
            fresh = load_config(home=srv.cfg.home)
        except Exception:  # noqa: BLE001 - a broken file must not drop the server
            return srv.cfg

        srv.cfg = replace(
            fresh,
            **{field: getattr(srv.cfg, field) for field in RESTART_FIELDS},
        )
        srv.settings_mtime = mtime
        return srv.cfg

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _host_ok(self, cfg: Settings) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        host = host.split(":")[0] if not host.startswith("[") else host.split("]")[0] + "]"
        configured = {
            item.strip().lower()
            for item in cfg.allowed_hosts.split(",")
            if item.strip()
        }
        allowed = configured or {"localhost", "127.0.0.1", "[::1]"}
        return host in allowed

    def _client_ip(self, cfg: Settings) -> str:
        peer = self.client_address[0]
        if cfg.trust_proxy and peer in {"127.0.0.1", "::1"}:
            forwarded = (
                self.headers.get("CF-Connecting-IP")
                or self.headers.get("X-Forwarded-For")
                or ""
            )
            first = forwarded.split(",")[0].strip()
            if first:
                return first
        return peer

    def _rate_ok(self, cfg: Settings, path: str) -> bool:
        if path not in MODEL_PATHS:
            return True
        now = time.time()
        who = f"{id(self._srv)}:{self._client_ip(cfg)}"
        with _RATE_LOCK:
            recent = [stamp for stamp in _RATE.get(who, []) if now - stamp < 60]
            if len(recent) >= cfg.rate_limit:
                _RATE[who] = recent
                return False
            recent.append(now)
            _RATE[who] = recent
        return True

    def _origin_ok(self, cfg: Settings) -> bool:
        """Same-origin (or allowlisted host) and a CSRF token for POSTs."""
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        parsed = urlparse(origin)
        host = (parsed.hostname or "").lower()
        if not host:
            return False
        allowed = {
            item.strip().lower()
            for item in cfg.allowed_hosts.split(",")
            if item.strip()
        } or {"localhost", "127.0.0.1", "::1"}
        request_host = (self.headers.get("Host") or "").split(":")[0].lower()
        if host not in allowed and host != request_host:
            return False
        return self.headers.get("X-CSRF-Token", "") == self._srv.csrf

    # ---------------------------------------------------------- plumbing
    def _send(
        self,
        status: int,
        body: bytes | str,
        ctype: str,
        extra: dict[str, str] | None = None,
    ) -> None:
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if not extra or "Cache-Control" not in extra:
            self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, payload, status: int = 200, extra: dict[str, str] | None = None) -> None:
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False),
            "application/json; charset=utf-8",
            extra=extra,
        )

    def _unauthorized(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="engram", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _static(self, name: str) -> bool:
        """Serve any file under the static root, including nested folders."""
        root = self._srv.static_dir
        target = (root / name).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            return False
        ctype = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
        self._send(200, target.read_bytes(), ctype)
        return True

    def _allowed(self) -> bool:
        cfg = self._cfg()
        if not self._host_ok(cfg):
            self._json({"error": "host not allowed"}, 421)
            return False
        if auth.check(self.headers.get("Authorization", ""), cfg.token):
            return True
        self._unauthorized()
        return False

    def _multipart(self, length: int) -> dict | None:
        """Minimal multipart/form-data reader for uploads and share sheets."""
        header = self.headers.get("Content-Type", "")
        boundary_match = re.search(r'boundary="?([^";]+)"?', header)
        if not boundary_match:
            return None
        boundary = boundary_match.group(1).encode("ascii", errors="ignore")
        if not boundary:
            return None
        if length > 64 * 1024 * 1024:
            return None

        raw = self.rfile.read(length)
        files: list[dict] = []
        fields: dict[str, str] = {}
        for chunk in raw.split(b"--" + boundary):
            if chunk.startswith(b"\r\n"):
                chunk = chunk[2:]
            if chunk.endswith(b"\r\n"):
                chunk = chunk[:-2]
            if not chunk or chunk == b"--":
                continue
            head, separator, body = chunk.partition(b"\r\n\r\n")
            if not separator:
                continue
            disposition = head.decode("latin-1", errors="replace")
            filename = re.search(r'filename="([^"]*)"', disposition)
            name = re.search(r'name="([^"]*)"', disposition)
            if filename:
                files.append({"filename": filename.group(1), "data": body})
            elif name:
                fields[name.group(1)] = body.decode("utf-8", errors="replace")
        return {"files": files, "fields": fields}

    def _attachment(self, route) -> None:
        rel = (parse_qs(route.query).get("path") or [""])[0].strip()
        if not rel:
            return self._json({"error": "missing path"}, 400)
        try:
            target = api.attachment_file(self._cfg(), rel)
        except RuntimeError as exc:
            return self._json({"error": str(exc)}, 404)

        suffix = target.suffix.lower()
        if suffix not in api.ATTACHMENT_SUFFIXES:
            return self._json({"error": "file type not allowed"}, 404)
        ctype = CONTENT_TYPES.get(suffix, "application/octet-stream")
        inline = suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}
        disposition = "inline" if inline else "attachment"
        self._send(
            200,
            target.read_bytes(),
            ctype,
            extra={
                "Content-Disposition": f'{disposition}; filename="{target.name}"',
                "Cache-Control": "private, max-age=86400",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )

    # ------------------------------------------------------------ routes
    def _stream_answer(self, body: dict) -> None:
        question = (body.get("q") or "").strip()
        if not question:
            return self._json({"error": "empty question"}, 400)
        if not _STREAMS.acquire(blocking=False):
            return self._json({"error": "too many answers at once"}, 429)

        cfg = self._cfg()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.connection.settimeout(30)

            with closing(sqlite.connect(cfg.db_path)) as conn:
                for event in api.answer_stream(
                    conn, cfg, question, history=body.get("history")
                ):
                    payload = (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")
                    self.wfile.write(f"{len(payload):X}\r\n".encode("ascii"))
                    self.wfile.write(payload + b"\r\n")
                    self.wfile.flush()

            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, TimeoutError, ConnectionError):
            pass
        finally:
            _STREAMS.release()

    def do_GET(self):  # noqa: N802
        route = urlparse(self.path)

        if route.path in ("/healthz", "/readyz"):
            cfg = self._cfg()
            if not self._host_ok(cfg):
                return self._json({"error": "host not allowed"}, 421)
            if route.path == "/healthz":
                return self._json({"ok": True})
            if not cfg.db_path.is_file():
                return self._json(
                    {
                        "ready": False,
                        "checks": {"index": False},
                        "files": 0,
                        "passages": 0,
                    },
                    503,
                )
            with closing(sqlite.connect(cfg.db_path)) as conn:
                payload = api.readyz(conn, cfg)
            return self._json(payload, 200 if payload["ready"] else 503)
        if route.path == "/api/csrf":
            if not self._allowed():
                return
            return self._json({"token": self._srv.csrf})

        if not self._allowed():
            return

        if not self._rate_ok(self._cfg(), route.path):
            return self._json(
                {"error": "too many requests; try again in a minute"},
                429,
                extra={"Retry-After": "60"},
            )

        if route.path == "/api/attachment":
            return self._attachment(route)
        if route.path == "/api/export/vault":
            try:
                result = api.export_vault_bytes(self._cfg())
            except RuntimeError as exc:
                return self._json({"error": str(exc)}, 500)
            return self._send(
                200,
                result["data"],
                "application/zip",
                extra={
                    "Content-Disposition": f'attachment; filename="{result["filename"]}"'
                },
            )

        if route.path in ("/", "/index.html"):
            if self._static("index.html"):
                return
            return self._send(200, MISSING_UI, "text/html; charset=utf-8")
        if self._static(route.path.lstrip("/")):
            return

        # Single-page routes: anything without a file extension is the app.
        last = route.path.rsplit("/", 1)[-1]
        if (
            not route.path.startswith("/api/")
            and "." not in last
            and self._static("index.html")
        ):
            return

        status, payload = routes.get(self._cfg(), route.path, route.query)
        return self._json(payload, status)

    def do_POST(self):  # noqa: N802
        if not self._allowed():
            return
        route = urlparse(self.path)
        cfg = self._cfg()

        if not self._origin_ok(cfg):
            return self._json({"error": "cross-origin request refused"}, 403)
        if not self._rate_ok(cfg, route.path):
            return self._json(
                {"error": "too many requests; try again in a minute"},
                429,
                extra={"Retry-After": "60"},
            )

        length = int(self.headers.get("Content-Length") or 0)
        ctype = self.headers.get("Content-Type", "")
        if length > MAX_JSON_BODY and not ctype.startswith("multipart/form-data"):
            return self._json({"error": "request body is too large"}, 413)

        if route.path in (
            "/api/upload",
            "/api/transcribe",
            "/share",
        ) or ctype.startswith("multipart/form-data"):
            parts = self._multipart(length)
            if parts is None:
                return self._json({"error": "bad or oversized upload"}, 400)
            files = parts["files"]
            if route.path == "/api/upload":
                status, payload = routes.upload(self._cfg(), files)
            elif route.path == "/api/transcribe":
                if not files:
                    return self._json({"error": "no recording"}, 400)
                status, payload = routes.transcribe_and_capture(
                    self._cfg(),
                    files[0]["filename"],
                    files[0]["data"],
                )
            elif route.path == "/share":
                status, payload = routes.share(self._cfg(), parts["fields"])
                if status == 200 and isinstance(payload, dict) and payload.get("path"):
                    self.send_response(303)
                    self.send_header(
                        "Location",
                        "/note?path=" + quote(str(payload["path"]), safe=""),
                    )
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
            else:
                status, payload = 404, {"error": "not found"}
            return self._json(payload, status)

        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "bad json"}, 400)

        if route.path == "/api/ask/stream":
            return self._stream_answer(body)

        status, payload = routes.post(self._cfg(), route.path, body)
        return self._json(payload, status)


def _daily_digest(cfg: Settings) -> None:
    """Write one digest note a day at the configured time (S11.7)."""
    written = ""
    while True:
        try:
            current = load_config(home=cfg.home)
            now = datetime.now(UTC).astimezone()
            today = now.date().isoformat()
            if (
                current.daily_digest
                and written != today
                and now.strftime("%H:%M") >= current.digest_time
            ):
                with closing(sqlite.connect(current.db_path)) as conn:
                    data = api.digest(conn, current)
                api.write_digest(current, data)
                written = today
        except Exception:  # noqa: BLE001 - a digest must not stop the app
            pass
        time.sleep(60)


def _research_loop(cfg: Settings) -> None:
    while True:
        try:
            current = load_config(home=cfg.home)
            api.run_research(current)
        except Exception:  # noqa: BLE001 - research must not stop the app
            pass
        time.sleep(1800)


def _bind(host: str, port: int, cfg: Settings) -> EngramServer:
    try:
        return EngramServer((host, port), Handler, cfg)
    except OSError:
        if port == 0:
            raise
        print(f"port {port} is busy, taking a free one")
        return EngramServer((host, 0), Handler, cfg)


def serve(
    cfg: Settings | None = None,
    host: str = "127.0.0.1",
    port: int = 7843,
    open_browser: bool = False,
) -> None:
    cfg = cfg or load_config()
    server = _bind(host, port, cfg)
    actual = server.server_address[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{shown}:{actual}/"

    print(f"engram ui  {url}")
    print(f"bind       {host}:{actual}   auth: {'on' if cfg.token else 'off'}")
    print(f"vault      {cfg.vault}")

    watcher = None
    if cfg.watch:
        from ..watcher import Watcher

        watcher = Watcher(cfg, cfg.watch_interval).start()
        print(f"watch      on ({cfg.watch_interval:g}s)")

    if cfg.daily_digest:
        threading.Thread(target=_daily_digest, args=(cfg,), daemon=True).start()
        print("digest     one note a day")

    threading.Thread(target=_research_loop, args=(cfg,), daemon=True).start()

    print("ctrl+c to stop")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        if watcher is not None:
            watcher.stop()
        server.server_close()
