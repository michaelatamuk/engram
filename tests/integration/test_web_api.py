import base64
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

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

        self.server = EngramServer(
            ("127.0.0.1", 0), Handler, self.cfg, static_dir=self._ui()
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self._tmp.cleanup()

    def _ui(self) -> Path:
        ui = Path(self._tmp.name) / "ui"
        ui.mkdir(exist_ok=True)
        (ui / "index.html").write_text("<html>engram</html>", encoding="utf-8")
        return ui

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

    def _post(self, path: str, payload: dict):
        credentials = base64.b64encode(f"engram:{TOKEN}".encode()).decode()
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {credentials}",
            },
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())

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

    def test_answer_stream_reports_sources_and_errors(self):
        from unittest.mock import patch

        from engram.core.errors import ModelUnavailable

        request = urllib.request.Request(
            self.base + "/api/ask/stream",
            data=json.dumps({"q": "Kafka"}).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Basic "
                + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
            },
        )
        with patch(
            "engram.api.llm.chat_stream",
            side_effect=ModelUnavailable("endpoint is down"),
        ), urllib.request.urlopen(request, timeout=10) as response:
            events = [
                json.loads(line)
                for line in response.read().decode("utf-8").splitlines()
                if line.strip()
            ]

        self.assertEqual(events[0]["type"], "sources")
        self.assertTrue(events[0]["sources"])
        self.assertEqual(events[-1]["type"], "error")
        self.assertIn("endpoint is down", events[-1]["error"])


    def _multipart(self, path: str, filename: str, data: bytes, token=TOKEN):
        boundary = "----engramtest"
        body = b"".join(
            [
                f"--{boundary}\r\n".encode(),
                (
                    "Content-Disposition: form-data; name=\"file\"; "
                    f'filename="{filename}"\r\n'
                ).encode(),
                b"Content-Type: application/octet-stream\r\n\r\n",
                data,
                f"\r\n--{boundary}--\r\n".encode(),
            ]
        )
        request = urllib.request.Request(
            self.base + path, data=body, method="POST"
        )
        request.add_header(
            "Content-Type", f"multipart/form-data; boundary={boundary}"
        )
        if token is not None:
            request.add_header(
                "Authorization",
                "Basic " + base64.b64encode(f"engram:{token}".encode()).decode(),
            )
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())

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

        request = urllib.request.Request(
            self.base
            + "/api/attachment?path="
            + first["files"][0]["path"]
        )
        request.add_header(
            "Authorization",
            "Basic " + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.read(), png)
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertIn("inline", response.headers["Content-Disposition"])
            self.assertIn("private", response.headers["Cache-Control"])

        evil = self.cfg.vault / "attachments" / "evil.svg"
        evil.write_text("<svg><script>alert(1)</script></svg>", encoding="utf-8")
        bad = urllib.request.Request(
            self.base + "/api/attachment?path=attachments/evil.svg"
        )
        bad.add_header(
            "Authorization",
            "Basic " + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(bad, timeout=5)
        self.assertEqual(caught.exception.code, 404)
        caught.exception.close()

    def test_transcribe_mocked_becomes_a_note(self):
        with patch(
            "engram.interfaces.web.routes.llm.transcribe",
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
            "engram.interfaces.web.routes.llm.transcribe",
            side_effect=RuntimeError("no speech endpoint"),
        ):
            status, payload = self._multipart(
                "/api/transcribe", "voice.webm", b"fake-audio"
            )

        self.assertEqual(status, 200)
        self.assertIn("no speech endpoint", payload["error"])


    def _post_json(self, path: str, payload: dict, token=TOKEN):
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Basic "
                + base64.b64encode(f"engram:{token}".encode()).decode(),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_share_target_captures_text_multipart(self):
        boundary = "----engramshare"
        body = b"".join(
            [
                f"--{boundary}\r\n".encode(),
                b'Content-Disposition: form-data; name="title"\r\n\r\n',
                b"Shared thought\r\n",
                f"--{boundary}\r\n".encode(),
                b'Content-Disposition: form-data; name="text"\r\n\r\n',
                b"Remember the shared target.\r\n",
                f"--{boundary}--\r\n".encode(),
            ]
        )
        request = urllib.request.Request(
            self.base + "/share", data=body, method="POST"
        )
        request.add_header(
            "Content-Type", f"multipart/form-data; boundary={boundary}"
        )
        request.add_header(
            "Authorization",
            "Basic " + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
        )

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(NoRedirect)
        try:
            opener.open(request, timeout=10)
            self.fail("the share target should redirect to the note")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 303)
            location = exc.headers["Location"]
            exc.close()

        self.assertIn("/note?path=", location)
        inbox = list((self.cfg.vault / "inbox").glob("*.md"))
        self.assertTrue(inbox)
        self.assertIn(
            "shared target", inbox[-1].read_text(encoding="utf-8")
        )

    def test_security_headers_and_csrf(self):
        request = urllib.request.Request(self.base + "/api/stats")
        request.add_header(
            "Authorization",
            "Basic " + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
            self.assertEqual(response.headers["X-Frame-Options"], "DENY")

        token_request = urllib.request.Request(self.base + "/api/csrf")
        token_request.add_header(
            "Authorization",
            "Basic " + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
        )
        with urllib.request.urlopen(token_request, timeout=5) as response:
            csrf = json.loads(response.read())["token"]

        forged = urllib.request.Request(
            self.base + "/api/settings",
            data=b'{"values":{"search.results_per_page":7}}',
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Origin": "https://evil.example",
                "Authorization": "Basic "
                + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
            },
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(forged, timeout=5)
        self.assertEqual(caught.exception.code, 403)
        caught.exception.close()

        good = urllib.request.Request(
            self.base + "/api/settings",
            data=b'{"values":{"search.results_per_page":6}}',
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Origin": self.base,
                "X-CSRF-Token": csrf,
                "Authorization": "Basic "
                + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
            },
        )
        with urllib.request.urlopen(good, timeout=5) as response:
            self.assertEqual(response.status, 200)

    def test_foreign_host_is_rejected(self):
        request = urllib.request.Request(self.base + "/healthz")
        request.add_header("Host", "evil.example")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 421)
        caught.exception.close()

    def test_oversized_json_is_rejected(self):
        request = urllib.request.Request(
            self.base + "/api/settings",
            data=b"x" * (3 * 1024 * 1024),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Basic "
                + base64.b64encode(f"engram:{TOKEN}".encode()).decode(),
            },
        )
        try:
            urllib.request.urlopen(request, timeout=10)
            self.fail("the oversized body should be rejected")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 413)
            exc.close()
        except (
            ConnectionAbortedError,
            ConnectionResetError,
            urllib.error.URLError,
        ):
            # The server refuses before reading three megabytes; the client may
            # see the socket close instead of a response. Both are a rejection.
            pass

    def test_health_and_readiness_need_no_auth(self):
        for path, key in (("/healthz", "ok"), ("/readyz", "ready")):
            with urllib.request.urlopen(self.base + path, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read())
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
        self.server.cfg = self.cfg

    def test_third_model_call_is_429(self):
        for _ in range(2):
            status, _ = self._request("/api/search?q=kafka", TOKEN)
            self.assertEqual(status, 200)

        status, _ = self._request("/api/search?q=kafka", TOKEN)
        self.assertEqual(status, 429)


if __name__ == "__main__":
    unittest.main()
