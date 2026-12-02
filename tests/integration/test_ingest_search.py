import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class IngestSearchTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)

        vault = root / "vault"
        vault.mkdir()
        (vault / "kafka.md").write_text(
            "# Kafka\n\nWe dropped Kafka because of operational cost.",
            encoding="utf-8",
        )
        (vault / "deploy.md").write_text(
            "# Deploy\n\nRollback is one command.",
            encoding="utf-8",
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            chunk_size=1200,
            chunk_overlap=200,
        )
        self.conn = sqlite.connect(self.cfg.db_path)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_ingest_counts_new_files(self):
        counters = api.ingest(self.conn, self.cfg)
        self.assertEqual(counters["new"], 2)
        self.assertGreater(counters["chunks"], 0)

    def test_reingest_is_incremental(self):
        api.ingest(self.conn, self.cfg)
        counters = api.ingest(self.conn, self.cfg)
        self.assertEqual(counters["unchanged"], 2)
        self.assertEqual(counters["chunks"], 0)

    def test_search_returns_the_right_note(self):
        api.ingest(self.conn, self.cfg)
        hits = api.search(self.conn, self.cfg, "Kafka operational cost")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["path"], "kafka.md")

    def test_snippet_does_not_repeat_the_heading(self):
        api.ingest(self.conn, self.cfg)
        hits = api.search(self.conn, self.cfg, "rollback")
        self.assertTrue(hits[0]["snippet"].startswith("Rollback"))

    def test_changing_the_model_requires_a_reset(self):
        api.ingest(self.conn, self.cfg)
        with self.assertRaises(RuntimeError):
            api.ingest(self.conn, replace(self.cfg, embed_dim=128))


if __name__ == "__main__":
    unittest.main()
