import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import config
from engram.interfaces import watcher
from engram.store import sqlite
from engram.store.sqlite import meta as meta_store


class WatcherTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.cfg.vault.mkdir(parents=True)
        (self.cfg.vault / "note.md").write_text("# Note\n\nfirst text", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_first_poll_indexes_and_later_polls_are_quiet(self):
        first = watcher.poll(self.cfg)
        self.assertIsNotNone(first)
        self.assertEqual(first["new"], 1)

        self.assertIsNone(watcher.poll(self.cfg))

    def test_a_change_triggers_another_ingest(self):
        watcher.poll(self.cfg)
        (self.cfg.vault / "note.md").write_text("# Note\n\nsecond text", encoding="utf-8")

        counters = watcher.poll(self.cfg)

        self.assertIsNotNone(counters)
        self.assertEqual(counters["updated"], 1)

    def test_a_new_file_is_noticed(self):
        watcher.poll(self.cfg)
        (self.cfg.vault / "another.md").write_text("# Another\n\nbody", encoding="utf-8")

        counters = watcher.poll(self.cfg)

        self.assertIsNotNone(counters)
        self.assertEqual(counters["new"], 1)

    def test_signature_tracks_size_and_time(self):
        before = watcher.signature(self.cfg.vault)
        (self.cfg.vault / "note.md").write_text("# Note\n\nlonger text here", "utf-8")
        after = watcher.signature(self.cfg.vault)
        self.assertNotEqual(before, after)

    def test_the_signature_survives_a_restart(self):
        watcher.poll(self.cfg)
        conn = sqlite.connect(self.cfg.db_path)
        try:
            stored = meta_store.meta_get(conn, watcher.SIGNATURE_KEY)
        finally:
            conn.close()
        self.assertIsNotNone(stored)


if __name__ == "__main__":
    unittest.main()
