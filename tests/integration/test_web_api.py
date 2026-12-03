import base64
import json
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from engram import api, config
from engram.interfaces.web.asgi import create_app
from engram.store import sqlite

TOKEN = "secret"


def _auth(token: str) -> dict[str, str]:
    credentials = base64.b64encode(f"engram:{token}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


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

        self.app = create_app(self.cfg, static_dir=self._ui())
        self.client = TestClient(self.app, base_url="http://127.0.0.1")
        self.base = "http://127.0.0.1"

    def tearDown(self):
        self.client.close()
        self._tmp.cleanup()

    def _ui(self) -> Path:
        ui = Path(self._tmp.name) / "ui"
        ui.mkdir(exist_ok=True)
        (ui / "index.html").write_text("<html>engram</html>", encoding="utf-8")
        return ui

    def _request(self, path: str, token: str | None = None):
        headers = _auth(token) if token is not None else {}
        response = self.client.get(path, headers=headers)
        try:
            payload = response.json()
        except ValueError:
            payload = None
        return response.status_code, payload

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
        response = self.client.get("/", headers=_auth(TOKEN))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"engram", response.content)

    def _post(self, path: str, payload: dict):
        response = self.client.post(path, json=payload, headers=_auth(TOKEN))
        return response.status_code, response.json()

    def test_digest_endpoint(self):
        status, payload = self._request("/api/digest", TOKEN)
        self.assertEqual(status, 200)
        self.assertIn("date", payload)
        self.assertIn("tasks", payload)

    def test_related_endpoint(self):
        status, payload = self._request("/api/related?path=kafka.md", TOKEN)
        self.assertEqual(status, 200)
        self.assertIn("items", payload)

    def test_reindex_job_runs_to_completion(self):
        status, job = self._post("/api/jobs/reindex", {})
        self.assertEqual(status, 202)
        self.assertEqual(job["status"], "running")

        for _ in range(50):
            _, current = self._request(f"/api/jobs/{job['id']}", TOKEN)
            if current["status"] != "running":
                break
            time.sleep(0.1)

        self.assertEqual(current["status"], "done")
        self.assertIsNotNone(current["counters"])

    def test_unknown_job_is_404(self):
        status, _ = self._request("/api/jobs/nope", TOKEN)
        self.assertEqual(status, 404)

    def test_openapi_document_lists_real_endpoints(self):
        status, payload = self._request("/api/openapi.json", TOKEN)
        self.assertEqual(status, 200)
        self.assertIn("/api/stats", payload["paths"])
        self.assertIn("/api/ask", payload["paths"])
        self.assertEqual(payload["openapi"], "3.1.0")

    def test_answer_stream_reports_sources_and_errors(self):
        from engram.core.errors import ModelUnavailable

        with patch(
            "engram.providers.llm.chat_stream",
            side_effect=ModelUnavailable("endpoint is down"),
        ):
            response = self.client.post(
                "/api/ask/stream",
                json={"q": "Kafka"},
                headers=_auth(TOKEN),
            )
            events = [
                json.loads(line)
                for line in response.text.splitlines()
                if line.strip()
            ]

        self.assertEqual(events[0]["type"], "sources")
        self.assertTrue(events[0]["sources"])
        self.assertEqual(events[-1]["type"], "error")
        self.assertIn("endpoint is down", events[-1]["error"])

    def _multipart(self, path: str, filename: str, data: bytes, token=TOKEN):
        headers = _auth(token) if token is not None else {}
        response = self.client.post(
            path,
            files={"file": (filename, data, "application/octet-stream")},
            headers=headers,
        )
        return response.status_code, response.json()

    def test_upload_note_becomes_indexed(self):
        status, payload = self._multipart(
            "/api/upload",
            "meeting.md",
            b"# Meeting\n\nThe budget is approved.",
        )

        self.assertEqual(status, 200)
        stored = payload["files"][0]
        self.assertTrue(stored["path"].startswith("inbox/"))
        self.assertEqual(stored["kind"], "note")
        self.assertIn(
            "budget is approved",
            (self.cfg.vault / stored["path"]).read_text(encoding="utf-8"),
        )

        conn = sqlite.connect(self.cfg.db_path)
        try:
            self.assertTrue(
                any(
                    hit["path"] == stored["path"]
                    for hit in api.search(conn, self.cfg, "budget approved")
                )
            )
        finally:
            conn.close()

    def test_upload_rejects_unknown_note_type(self):
        status, payload = self._multipart("/api/upload", "evil.exe", b"MZ")

        self.assertEqual(status, 200)
        self.assertIn("error", payload["files"][0])

    def test_attachment_is_deduplicated_and_served(self):
        png = b"\x89PNG\r\n\x1a\nfake"
        _, first = self._multipart("/api/upload", "shot.png", png)
        _, second = self._multipart("/api/upload", "shot.png", png)

        self.assertEqual(first["files"][0]["kind"], "attachment")
        self.assertFalse(first["files"][0]["duplicate"])
        self.assertTrue(second["files"][0]["duplicate"])
        self.assertEqual(first["files"][0]["path"], second["files"][0]["path"])

        response = self.client.get(
            "/api/attachment?path=" + first["files"][0]["path"],
            headers=_auth(TOKEN),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, png)
        self.assertEqual(response.headers["Content-Type"], "image/png")
        self.assertIn("inline", response.headers["Content-Disposition"])
        self.assertIn("private", response.headers["Cache-Control"])

        evil = self.cfg.vault / "attachments" / "evil.svg"
        evil.write_text("<svg><script>alert(1)</script></svg>", encoding="utf-8")
        bad = self.client.get(
            "/api/attachment?path=attachments/evil.svg", headers=_auth(TOKEN)
        )
        self.assertEqual(bad.status_code, 404)

    def test_transcribe_mocked_becomes_a_note(self):
        with patch(
            "engram.interfaces.web.uploads.llm.transcribe",
            return_value="buy milk and call the dentist",
        ):
            status, payload = self._multipart(
                "/api/transcribe", "voice.webm", b"fake-audio"
            )

        self.assertEqual(status, 200)
        self.assertEqual(payload["text"], "buy milk and call the dentist")
        self.assertTrue(payload["path"].startswith("inbox/"))

    def test_transcribe_reports_a_model_error(self):
        with patch(
            "engram.interfaces.web.uploads.llm.transcribe",
            side_effect=RuntimeError("no speech endpoint"),
        ):
            status, payload = self._multipart(
                "/api/transcribe", "voice.webm", b"fake-audio"
            )

        self.assertEqual(status, 200)
        self.assertIn("no speech endpoint", payload["error"])

    def _post_json(self, path: str, payload: dict, token=TOKEN):
        response = self.client.post(path, json=payload, headers=_auth(token))
        return response.status_code, response.json()

    def test_share_target_captures_text_multipart(self):
        response = self.client.post(
            "/share",
            files={
                "title": (None, "Shared thought"),
                "text": (None, "Remember the shared target."),
            },
            headers=_auth(TOKEN),
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 303)
        location = response.headers["Location"]
        self.assertIn("/note?path=", location)
        inbox = list((self.cfg.vault / "inbox").glob("*.md"))
        self.assertTrue(inbox)
        self.assertIn(
            "shared target", inbox[-1].read_text(encoding="utf-8")
        )

    def test_vault_export_is_a_zip_download(self):
        response = self.client.get("/api/export/vault", headers=_auth(TOKEN))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "application/zip")
        self.assertTrue(response.content.startswith(b"PK"))
        self.assertIn(
            "attachment", response.headers["Content-Disposition"]
        )

    def test_security_headers_and_csrf(self):
        response = self.client.get("/api/stats", headers=_auth(TOKEN))
        self.assertIn(
            "default-src 'self'", response.headers["Content-Security-Policy"]
        )
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

        token_response = self.client.get("/api/csrf", headers=_auth(TOKEN))
        csrf = token_response.json()["token"]

        forged = self.client.post(
            "/api/settings",
            content=b'{"values":{"search.results_per_page":7}}',
            headers={
                "Content-Type": "application/json",
                "Origin": "https://evil.example",
                **_auth(TOKEN),
            },
        )
        self.assertEqual(forged.status_code, 403)

        good = self.client.post(
            "/api/settings",
            content=b'{"values":{"search.results_per_page":6}}',
            headers={
                "Content-Type": "application/json",
                "Origin": self.base,
                "X-CSRF-Token": csrf,
                **_auth(TOKEN),
            },
        )
        self.assertEqual(good.status_code, 200)

    def test_foreign_host_is_rejected(self):
        response = self.client.get("/healthz", headers={"Host": "evil.example"})
        self.assertEqual(response.status_code, 421)

    def test_oversized_json_is_rejected(self):
        response = self.client.post(
            "/api/settings",
            content=b"x" * (3 * 1024 * 1024),
            headers={"Content-Type": "application/json", **_auth(TOKEN)},
        )
        self.assertEqual(response.status_code, 413)

    def test_health_and_readiness_need_no_auth(self):
        for path, key in (("/healthz", "ok"), ("/readyz", "ready")):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertIn(key, payload)

        status, _ = self._request("/api/stats")
        self.assertEqual(status, 401)

    def test_settings_are_masked_and_hot_reloaded(self):
        status, payload = self._post_json(
            "/api/settings",
            {"values": {"answers.api_key": "sk-live", "search.results_per_page": 7}},
        )
        self.assertEqual(status, 200)
        self.assertNotIn("sk-live", json.dumps(payload))

        _, listed = self._request("/api/settings", TOKEN)
        self.assertNotIn("sk-live", json.dumps(listed))
        values = {item["key"]: item for item in listed["settings"]}
        self.assertEqual(values["answers.api_key"]["value"], "set")
        self.assertEqual(values["search.results_per_page"]["value"], 7)

        # The running server reads the file on the next request.
        _, health = self._request("/api/health", TOKEN)
        self.assertEqual(health["files"], 1)
        self.assertIn("passages", health["sentence"])

    def test_bad_setting_is_a_clean_error(self):
        status, payload = self._post_json(
            "/api/settings", {"values": {"search.results_per_page": 500}}
        )

        self.assertEqual(status, 400)
        self.assertIn("Results per page", payload["error"])


class RateLimitTest(WebApiTest):
    def setUp(self):
        super().setUp()
        self.cfg = replace(self.cfg, rate_limit=2)
        self.app.state.cfg = self.cfg

    def test_third_model_call_is_429(self):
        for _ in range(2):
            status, _ = self._request("/api/search?q=kafka", TOKEN)
            self.assertEqual(status, 200)

        status, _ = self._request("/api/search?q=kafka", TOKEN)
        self.assertEqual(status, 429)


if __name__ == "__main__":
    unittest.main()
