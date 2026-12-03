import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.store import sqlite
from engram.store.sqlite import meta as meta_store


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_capture_writes_a_note_with_front_matter(self):
        result = api.add_capture(self.cfg, "Remember the banana protocol.", tags=("ops",))

        self.assertFalse(result["duplicate"])
        self.assertTrue(result["path"].startswith("inbox/"))
        text = (self.cfg.vault / result["path"]).read_text(encoding="utf-8")
        self.assertIn("source: \"text\"", text)
        self.assertIn("tags: [\"ops\"]", text)
        self.assertIn("# Remember the banana protocol.", text)

    def test_capture_is_indexed_immediately(self):
        api.add_capture(self.cfg, "The banana protocol rotates keys hourly.")

        conn = sqlite.connect(self.cfg.db_path)
        try:
            hits = api.search(conn, self.cfg, "banana protocol")
        finally:
            conn.close()

        self.assertTrue(hits)

    def test_the_same_text_is_captured_once(self):
        first = api.add_capture(self.cfg, "Only capture this once.")
        second = api.add_capture(self.cfg, "Only capture this once.")

        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["path"], second["path"])

    def test_indexing_can_be_deferred(self):
        api.add_capture(self.cfg, "Nothing to see yet.", index=False)

        conn = sqlite.connect(self.cfg.db_path)
        try:
            self.assertEqual(meta_store.counts(conn)["files"], 0)
        finally:
            conn.close()

    def test_triage_lists_untagged_inbox_notes(self):
        api.add_capture(self.cfg, "One untagged thought.")
        api.add_capture(self.cfg, "A tagged thought.", tags=("ops",))

        pending = api.triage(self.cfg)

        self.assertEqual(len(pending), 1)
        self.assertIn("untagged", pending[0]["title"])
        self.assertTrue(pending[0]["path"].startswith("inbox/"))

    def test_audio_import_transcribes_into_inbox(self):
        audio = self.cfg.vault / "meeting.m4a"
        audio.write_bytes(b"fake audio")
        with patch(
            "engram.providers.llm.transcribe",
            return_value="The meeting decided to ship on Friday.",
        ):
            result = api.import_audio(
                self.cfg, audio, title="Weekly meeting", tags=("meeting",)
            )

        self.assertFalse(result["duplicate"])
        text = (self.cfg.vault / result["path"]).read_text(encoding="utf-8")
        self.assertIn("ship on Friday", text)
        self.assertIn("audio:meeting.m4a", text)

    def test_url_capture_uses_the_page_title(self):
        with patch(
            "engram.parse.url.fetch",
            return_value=("Budget memo", "The budget is approved."),
        ):
            result = api.capture_url(self.cfg, "https://example.com/memo")

        text = (self.cfg.vault / result["path"]).read_text(encoding="utf-8")
        self.assertIn("# Budget memo", text)
        self.assertIn("https://example.com/memo", text)
        self.assertIn("The budget is approved.", text)


if __name__ == "__main__":
    unittest.main()
