import io
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class SiteExportTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        for folder in ("first", "second", "attachments"):
            (self.cfg.vault / folder).mkdir(parents=True)
        (self.cfg.vault / "attachments" / "ab12-shot.png").write_bytes(
            b"\x89PNG\r\n\x1a\n"
        )
        (self.cfg.vault / "notes.md").write_text(
            "---\ntitle: Alpha\n---\n# Alpha\n\n"
            "See [[first/beta]] and [[missing]].\n\n"
            "[shot](attachments/ab12-shot.png)\n",
            encoding="utf-8",
        )
        (self.cfg.vault / "first" / "beta.md").write_text(
            "# Beta\n\nBeta body.", encoding="utf-8"
        )
        (self.cfg.vault / "second" / "beta.md").write_text(
            "# Other beta", encoding="utf-8"
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            api.ingest(conn, self.cfg)
        finally:
            conn.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_site_zip_has_index_and_rewritten_links(self):
        result = api.export_site_bytes(self.cfg)
        archive = zipfile.ZipFile(io.BytesIO(result["data"]))
        names = set(archive.namelist())

        self.assertIn("index.html", names)
        self.assertIn("notes/notes.html", names)
        self.assertTrue(any(name.startswith("notes/beta") for name in names))
        alpha = archive.read("notes/notes.html").decode()
        self.assertIn('href="beta', alpha)
        self.assertNotIn("href='missing.md'", alpha)
        self.assertIn('href="../attachments/ab12-shot.png"', alpha)
        self.assertIn("attachments/ab12-shot.png", names)
        self.assertEqual(
            archive.read("attachments/ab12-shot.png"), b"\x89PNG\r\n\x1a\n"
        )
        self.assertIn("Alpha", alpha)
        self.assertTrue(result["filename"].endswith(".zip"))
        archive.close()

    def test_duplicate_stems_get_distinct_pages(self):
        result = api.export_site_bytes(self.cfg)
        archive = zipfile.ZipFile(io.BytesIO(result["data"]))
        pages = [
            name
            for name in archive.namelist()
            if name.startswith("notes/beta")
        ]
        self.assertEqual(len(pages), 2)
        self.assertNotEqual(pages[0], pages[1])
        archive.close()

    def test_index_lists_every_note(self):
        result = api.export_site_bytes(self.cfg)
        archive = zipfile.ZipFile(io.BytesIO(result["data"]))
        index = archive.read("index.html").decode()
        self.assertIn("Alpha", index)
        self.assertIn("beta", index)
        self.assertIn("notes/notes.html", index)
        archive.close()


if __name__ == "__main__":
    unittest.main()
