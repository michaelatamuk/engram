import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.interfaces.web.server import EngramServer, Handler
from engram.store import sqlite

TOKEN = "secret"


class WebApiTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)

        vault = root / "vault"
        vault.mkdir()
        (vault / "kafka.md").write_text(
            "# Kafka\n\nWe dropped Kafka because of operational cost.",
            encoding="utf-8",
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            token=TOKEN,
        )

        conn = sqlite.connect(self.cfg.db_path)
        api.ingest(conn, self.cfg)
        conn.close()

        self.server = EngramServer(("127.0.0.1", 0), Handler, self.cfg)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self._tmp.cleanup()

    def _request(self, path: str, token: str | None = None):
        request = urllib.request.Request(self.base + path)
        if token is not None:
            credentials = base64.b64encode(f"engram:{token}".encode()).decode()
            request.add_header("Authorization", f"Basic {credentials}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            exc.close()
            return exc.code, None

    def test_requires_auth(self):
        status, _ = self._request("/api/stats")
        self.assertEqual(status, 401)

    def test_stats_with_auth(self):
        status, payload = self._request("/api/stats", TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(payload["files"], 1)

    def test_search_with_auth(self):
        status, payload = self._request("/api/search?q=Kafka", TOKEN)
        self.assertEqual(status, 200)
        self.assertTrue(payload["items"])
        self.assertEqual(payload["items"][0]["path"], "kafka.md")

    def test_index_page_is_served(self):
        request = urllib.request.Request(self.base + "/")
        credentials = base64.b64encode(f"engram:{TOKEN}".encode()).decode()
        request.add_header("Authorization", f"Basic {credentials}")
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"engram", response.read())


if __name__ == "__main__":
    unittest.main()
