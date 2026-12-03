import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from engram import config
from engram.interfaces.web.asgi import create_app


class StaticServingTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)

        static = root / "static"
        (static / "assets").mkdir(parents=True)
        (static / "icons").mkdir()
        (static / "index.html").write_text("<html>engram</html>", encoding="utf-8")
        (static / "assets" / "app.js").write_text("export const x = 1;", encoding="utf-8")
        (static / "manifest.webmanifest").write_text("{}", encoding="utf-8")
        (static / "icons" / "icon-192.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (root / "outside.txt").write_text("secret", encoding="utf-8")

        vault = root / "vault"
        (vault / "reading").mkdir(parents=True)
        (vault / "reading" / "paper.pdf").write_bytes(
            b"%PDF-1.4\n% a test pdf\n%%EOF\n"
        )
        (vault / "notes").mkdir()
        (vault / "notes" / "atlas.md").write_text("# Atlas\n", encoding="utf-8")

        cfg = replace(config.load(home=root), token="")
        self.app = create_app(cfg, static_dir=static)
        self.client = TestClient(self.app, base_url="http://127.0.0.1")

    def tearDown(self):
        self.client.close()
        self._tmp.cleanup()

    def _get(self, path: str):
        response = self.client.get(path)
        return response.status_code, dict(response.headers), response.content

    def test_nested_static_file_is_served(self):
        status, headers, body = self._get("/assets/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["content-type"])
        self.assertIn(b"export const", body)

    def test_manifest_has_the_right_type(self):
        status, headers, _ = self._get("/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/manifest+json")

    def test_binary_icon_is_served(self):
        status, headers, body = self._get("/icons/icon-192.png")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "image/png")
        self.assertTrue(body.startswith(b"\x89PNG"))

    def test_traversal_outside_the_root_is_refused(self):
        status, _, _ = self._get("/../outside.txt")
        self.assertEqual(status, 404)

    def test_spa_routes_fall_back_to_the_index(self):
        status, headers, body = self._get("/settings")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])
        self.assertIn(b"engram", body)

    def test_api_paths_do_not_fall_back(self):
        status, _, _ = self._get("/api/unknown")
        self.assertEqual(status, 404)

    def test_pdf_file_is_served_inline_from_the_vault(self):
        status, headers, body = self._get("/api/file?path=reading/paper.pdf")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/pdf")
        self.assertEqual(headers["content-disposition"], 'inline; filename="paper.pdf"')
        self.assertEqual(headers["cache-control"], "private, max-age=86400")
        self.assertTrue(body.startswith(b"%PDF-1.4"))

    def test_file_endpoint_refuses_non_pdfs(self):
        status, _, _ = self._get("/api/file?path=notes/atlas.md")
        self.assertEqual(status, 404)

    def test_file_endpoint_refuses_traversal(self):
        status, _, _ = self._get("/api/file?path=../outside.pdf")
        self.assertEqual(status, 404)

    def test_file_endpoint_needs_a_path(self):
        status, _, _ = self._get("/api/file")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
