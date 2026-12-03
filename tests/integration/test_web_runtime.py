"""Runtime guarantees: threadpool execution, byte caps and one-worker safety."""

import asyncio
import base64
import os
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import httpx

from engram import api, config
from engram.interfaces.web.asgi import create_app
from engram.interfaces.web.serve import _daily_digest, _research_loop
from engram.store import sqlite

TOKEN = "secret"


def _auth() -> dict[str, str]:
    credentials = base64.b64encode(f"engram:{TOKEN}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()
        (vault / "note.md").write_text(
            "# Alpha\n\nAlpha protocol rotates keys.\n", encoding="utf-8"
        )
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            token=TOKEN,
        )
        conn = sqlite.connect(self.cfg.db_path)
        api.ingest(conn, self.cfg)
        conn.close()

        ui = root / "ui"
        ui.mkdir()
        (ui / "index.html").write_text("<html>engram</html>", encoding="utf-8")
        self.app = create_app(self.cfg, static_dir=ui)
        self.tiny = create_app(
            self.cfg,
            static_dir=ui,
            json_body_limit=64,
            upload_body_limit=64,
        )

    def tearDown(self):
        self._tmp.cleanup()

    def _client(self, app=None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app or self.app),
            base_url="http://127.0.0.1",
        )

    async def _chunked(self, app, path: str, ctype: str, status: int, text: str):
        async def body():
            yield b"x" * 200

        async with self._client(app) as client:
            response = await client.post(
                path,
                content=body(),
                headers={"Content-Type": ctype, **_auth()},
            )
        self.assertEqual(response.status_code, status, response.text)
        self.assertIn(text, response.json()["error"])
        self.assertEqual(
            response.headers.get("x-content-type-options"), "nosniff"
        )
        self.assertTrue(response.headers.get("content-security-policy"))
        self.assertNotIn("content-length", response.request.headers)

    def test_chunked_json_body_is_capped(self):
        asyncio.run(
            self._chunked(
                self.tiny,
                "/api/settings",
                "application/json",
                413,
                "too large",
            )
        )

    def test_declared_json_body_is_capped(self):
        async def run():
            async with self._client(self.tiny) as client:
                response = await client.post(
                    "/api/settings",
                    content=b"x" * 200,
                    headers={"Content-Type": "application/json", **_auth()},
                )
            self.assertEqual(response.status_code, 413, response.text)
            self.assertIn("too large", response.json()["error"])

        asyncio.run(run())

    def test_chunked_multipart_body_is_capped(self):
        asyncio.run(
            self._chunked(
                self.tiny,
                "/api/upload",
                "multipart/form-data; boundary=engram",
                400,
                "oversized upload",
            )
        )

    def test_content_encoding_is_rejected(self):
        async def run():
            async with self._client(self.tiny) as client:
                response = await client.post(
                    "/api/settings",
                    content=b"{}",
                    headers={
                        "Content-Type": "application/json",
                        "Content-Encoding": "gzip",
                        **_auth(),
                    },
                )
            self.assertEqual(response.status_code, 415, response.text)
            self.assertIn("encoding", response.json()["error"])

        asyncio.run(run())

    def test_normal_body_still_reaches_the_handler(self):
        async def run():
            async with self._client(self.tiny) as client:
                response = await client.post(
                    "/api/feedback",
                    json={"q": ""},
                    headers=_auth(),
                )
            self.assertEqual(response.status_code, 400, response.text)
            self.assertIn("empty question", response.json()["error"])

        asyncio.run(run())

    def test_concurrent_handlers_use_the_threadpool(self):
        barrier = threading.Barrier(2)

        def slow_search(*_args, **_kwargs):
            barrier.wait(timeout=5)
            return []

        async def run():
            async with self._client() as client:
                with patch("engram.api.search", slow_search):
                    return await asyncio.gather(
                        client.get("/api/search?q=alpha", headers=_auth()),
                        client.get("/api/search?q=alpha", headers=_auth()),
                    )

        responses = asyncio.run(run())
        self.assertEqual([item.status_code for item in responses], [200, 200])

    def test_multi_worker_environment_is_refused(self):
        with (
            patch.dict(os.environ, {"WEB_CONCURRENCY": "4"}),
            self.assertRaises(RuntimeError),
        ):
            create_app(self.cfg)

    def test_background_loops_stop_immediately(self):
        stop = threading.Event()
        stop.set()
        _daily_digest(self.cfg, stop)
        _research_loop(self.cfg, stop)


if __name__ == "__main__":
    unittest.main()
