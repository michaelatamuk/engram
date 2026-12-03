"""The TypeScript types and the Python responses must agree.

The client declares its shapes in web/src/api/types.ts. If a field is renamed
on the server, this test fails before the UI silently shows blanks.
"""

import base64
import json
import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from engram import api, config
from engram.interfaces.web.asgi import create_app
from engram.store import sqlite

ROOT = Path(__file__).resolve().parents[2]
TYPES = ROOT / "web" / "src" / "api" / "types.ts"
TOKEN = "secret"


def required_fields(type_name: str) -> set[str]:
    """Top-level, non-optional fields of an exported client type."""
    text = TYPES.read_text(encoding="utf-8")
    block = re.search(rf"export type {type_name} = \{{(.*?)\n\}};", text, re.S)
    if block is not None:
        return set(re.findall(r"^  (\w+):", block.group(1), re.M))

    alias = re.search(
        rf'export type {type_name} = (?:components\["schemas"\]|Schemas)\["(\w+)"\];',
        text,
    )
    if alias is None:
        raise AssertionError(f"{type_name} is missing from types.ts")

    generated = (ROOT / "web" / "src" / "api" / "generated.ts").read_text(
        encoding="utf-8"
    )
    schema = re.search(
        rf"^        {alias.group(1)}: \{{(.*?)^        \}}", generated, re.S | re.M
    )
    if schema is None:
        raise AssertionError(f"{alias.group(1)} is missing from generated.ts")
    return set(re.findall(r"^            (\w+):", schema.group(1), re.M))


class ApiContractTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()
        (vault / "note.md").write_text(
            "# Banana\n\nThe banana protocol rotates keys.", encoding="utf-8"
        )
        (vault / "reading").mkdir()
        (vault / "reading" / "slow.md").write_text(
            "---\n"
            "url: https://example.com/slow\n"
            "title: Slow\n"
            "author: Ada\n"
            "saved: 2026-12-01T09:00:00+00:00\n"
            "status: reading\n"
            "---\n"
            "Do fewer things.\n",
            encoding="utf-8",
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
            token=TOKEN,
        )
        conn = sqlite.connect(self.cfg.db_path)
        api.ingest(conn, self.cfg)
        conn.close()
        api.add_highlight(
            self.cfg,
            "reading/slow.md",
            "Do fewer things.",
            "the point",
            0,
            16,
        )

        self.client = TestClient(
            create_app(self.cfg), base_url="http://127.0.0.1"
        )

    def tearDown(self):
        self.client.close()
        self._tmp.cleanup()

    def _request(self, path: str, method: str = "GET", body: dict | None = None):
        credentials = base64.b64encode(f"engram:{TOKEN}".encode()).decode()
        response = self.client.request(
            method,
            path,
            json=body,
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/json",
            },
        )
        return response.status_code, json.loads(response.read())

    def test_stats_matches_the_client_type(self):
        status, payload = self._request("/api/stats")
        self.assertEqual(status, 200)
        self.assertLessEqual(required_fields("Stats"), set(payload))

    def test_search_matches_the_client_types(self):
        status, payload = self._request("/api/search?q=banana")
        self.assertEqual(status, 200)
        self.assertLessEqual(required_fields("SearchResponse"), set(payload))
        self.assertTrue(payload["items"])
        self.assertLessEqual(required_fields("Hit"), set(payload["items"][0]))

    def test_note_matches_the_client_type(self):
        status, payload = self._request("/api/note?path=note.md")
        self.assertEqual(status, 200)
        self.assertLessEqual(required_fields("NoteResponse"), set(payload))

    def test_related_matches_the_client_types(self):
        status, payload = self._request("/api/related?path=note.md")
        self.assertEqual(status, 200)
        self.assertLessEqual(required_fields("RelatedResponse"), set(payload))
        if payload["items"]:
            self.assertLessEqual(
                required_fields("RelatedHit"), set(payload["items"][0])
            )

    def test_digest_matches_the_client_type(self):
        status, payload = self._request("/api/digest")
        self.assertEqual(status, 200)
        self.assertLessEqual(required_fields("Digest"), set(payload))

    def test_reading_and_highlights_match_the_client_types(self):
        status, payload = self._request("/api/reading")
        self.assertEqual(status, 200)
        self.assertTrue(payload["items"])
        self.assertLessEqual(
            required_fields("ReadingItem"), set(payload["items"][0])
        )

        status, payload = self._request("/api/highlights")
        self.assertEqual(status, 200)
        self.assertTrue(payload["items"])
        self.assertLessEqual(
            required_fields("Highlight"), set(payload["items"][0])
        )

    def test_settings_and_health_match_the_client_types(self):
        status, payload = self._request("/api/settings")
        self.assertEqual(status, 200)
        self.assertTrue(payload["settings"])
        self.assertLessEqual(
            required_fields("SettingItem"), set(payload["settings"][0])
        )

        status, payload = self._request("/api/health")
        self.assertEqual(status, 200)
        self.assertLessEqual(required_fields("Health"), set(payload))

    def test_job_matches_the_client_type(self):
        status, job = self._request("/api/jobs/reindex", method="POST", body={})
        self.assertEqual(status, 202)
        self.assertLessEqual(required_fields("Job"), set(job))

        # Let the worker close its connection before the temp vault disappears.
        import time

        for _ in range(50):
            _, current = self._request(f"/api/jobs/{job['id']}")
            if current["status"] != "running":
                break
            time.sleep(0.1)


if __name__ == "__main__":
    unittest.main()
