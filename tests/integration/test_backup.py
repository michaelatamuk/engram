import json
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.store import sqlite
from engram.store.sqlite.insights import usage as usage_store


class BackupTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=self.root),
            vault=self.root / "vault",
            db_path=self.root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
        )
        self.cfg.vault.mkdir(parents=True)
        (self.cfg.vault / "one.md").write_text(
            "---\ntags: [ops]\n---\n# One\n\n## Section\n\n- first\n- second\n\n"
            "**bold** and [[two|Two]].\n\n"
            "The backup survives. <script>alert(1)</script>",
            encoding="utf-8",
        )
        (self.cfg.vault / "attachments").mkdir()
        (self.cfg.vault / "attachments" / "a.png").write_bytes(b"png-bytes")
        conn = sqlite.connect(self.cfg.db_path)
        try:
            api.ingest(conn, self.cfg)
        finally:
            conn.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_backup_has_a_verified_manifest(self):
        target = self.root / "backup.zip"
        result = api.backup(self.cfg, target)

        self.assertEqual(result["files"], 2)
        with zipfile.ZipFile(target) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["version"], 1)
            self.assertIn("one.md", manifest["files"])
            self.assertIn("manifest.json", archive.namelist())

    def test_restore_verifies_and_rebuilds(self):
        target = self.root / "backup.zip"
        api.backup(self.cfg, target)
        (self.cfg.vault / "one.md").write_text("changed", encoding="utf-8")
        (self.cfg.vault / "attachments" / "a.png").unlink()

        result = api.restore(self.cfg, target, force=True)

        self.assertEqual(
            (self.cfg.vault / "one.md").read_text(encoding="utf-8").startswith("---"),
            True,
        )
        self.assertEqual((self.cfg.vault / "attachments" / "a.png").read_bytes(), b"png-bytes")
        self.assertGreaterEqual(result["chunks"], 1)

    def test_restore_refuses_a_tampered_archive(self):
        target = self.root / "backup.zip"
        api.backup(self.cfg, target)

        with zipfile.ZipFile(target, "a") as archive:
            archive.writestr("vault/one.md", "tampered")

        with self.assertRaises(EngramError):
            api.restore(self.cfg, target, force=True)

    def test_restore_refuses_a_non_empty_vault(self):
        target = self.root / "backup.zip"
        api.backup(self.cfg, target)
        (self.cfg.vault / "extra.md").write_text("extra", encoding="utf-8")

        with self.assertRaises(EngramError):
            api.restore(self.cfg, target)

    def test_export_note_as_markdown_and_html(self):
        markdown = api.export_note(self.cfg, "one.md")
        html = api.export_note(self.cfg, "one.md", as_html=True)

        self.assertIn("The backup survives", markdown["text"])
        self.assertEqual(markdown["filename"], "one.md")
        self.assertIn("<h1>one</h1>", html["text"])
        self.assertIn("<h2>Section</h2>", html["text"])
        self.assertIn("<li>first</li>", html["text"])
        self.assertIn("<strong>bold</strong>", html["text"])
        self.assertIn('href="two.md"', html["text"])
        self.assertIn("The backup survives", html["text"])
        self.assertNotIn("<script>", html["text"])

    def test_export_digest(self):
        result = api.export_digest(self.cfg)

        self.assertIn("# Digest", result["text"])
        self.assertTrue(result["filename"].endswith(".md"))

    def test_usage_is_aggregated_without_prompt_text(self):
        conn = sqlite.connect(self.cfg.db_path)
        try:
            usage_store.add_model_call(
                conn, "2026-12-03T10:00:00+00:00", "qwen", "answer", "abc", 10, 5, 100
            )
            conn.commit()
            usage = api.model_usage(conn, days=30)
        finally:
            conn.close()

        self.assertEqual(usage["totals"]["calls"], 1)
        self.assertEqual(usage["items"][0]["purpose"], "answer")

    def test_model_audit_hashes_the_prompt(self):
        import time

        from engram.providers.usage import _record

        started = time.perf_counter()
        _record(
            self.cfg,
            "answer",
            "demo-model",
            "a very private note body",
            started,
            3,
            4,
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            row = conn.execute(
                "SELECT model, purpose, prompt_hash, prompt_tokens "
                "FROM model_calls ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()

        self.assertEqual(row["model"], "demo-model")
        self.assertEqual(row["purpose"], "answer")
        self.assertEqual(row["prompt_tokens"], 3)
        self.assertNotIn("private", row["prompt_hash"])
        self.assertEqual(len(row["prompt_hash"]), 64)


if __name__ == "__main__":
    unittest.main()
