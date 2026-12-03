import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite
from engram.store.sqlite import meta as meta_store

BODY = "The banana protocol rotates keys every hour and logs every exchange."


class DedupeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()

        (vault / "first.md").write_text(f"# First\n\n{BODY}", encoding="utf-8")
        (vault / "copy.md").write_text(f"# Copy\n\n{BODY}", encoding="utf-8")

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            rerank=False,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_identical_passages_collapse_to_one_result(self):
        hits = api.search(self.conn, self.cfg, "banana protocol")
        self.assertEqual(len(hits), 1)

    def test_the_duplicate_is_still_in_the_index(self):
        # Suppression is a view, not a deletion.
        hits = api.search(self.conn, self.cfg, "banana path:copy.md")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["path"], "copy.md")

    def test_both_files_remain_indexed(self):
        self.assertEqual(meta_store.counts(self.conn)["files"], 2)


if __name__ == "__main__":
    unittest.main()
