import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import IndexStale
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

    def test_deleted_note_is_removed_from_index(self):
        api.ingest(self.conn, self.cfg)
        (self.cfg.vault / "kafka.md").unlink()

        counters = api.ingest(self.conn, self.cfg)

        self.assertEqual(counters["removed"], 1)
        self.assertEqual(api.stats(self.conn, self.cfg)["files"], 1)
        hits = api.search(self.conn, self.cfg, "Kafka operational cost")
        self.assertTrue(all(hit["path"] != "kafka.md" for hit in hits))

    def test_emptied_note_leaves_no_chunks(self):
        api.ingest(self.conn, self.cfg)
        (self.cfg.vault / "kafka.md").write_text("", encoding="utf-8")

        counters = api.ingest(self.conn, self.cfg)

        self.assertEqual(counters["emptied"], 1)
        remaining = self.conn.execute(
            "SELECT COUNT(*) FROM chunks c JOIN files f ON f.id = c.file_id "
            "WHERE f.path = 'kafka.md'"
        ).fetchone()[0]
        self.assertEqual(remaining, 0)

    def test_renamed_note_keeps_one_row(self):
        api.ingest(self.conn, self.cfg)
        (self.cfg.vault / "kafka.md").rename(self.cfg.vault / "kafka-decision.md")

        counters = api.ingest(self.conn, self.cfg)

        self.assertEqual(counters["renamed"], 1)
        paths = [row[0] for row in self.conn.execute(
            "SELECT path FROM files ORDER BY path"
        )]
        self.assertEqual(paths, ["deploy.md", "kafka-decision.md"])

    def test_reconcile_can_be_disabled(self):
        api.ingest(self.conn, self.cfg)
        (self.cfg.vault / "deploy.md").unlink()

        api.ingest(self.conn, self.cfg, reconcile=False)

        self.assertEqual(api.stats(self.conn, self.cfg)["files"], 2)

    def test_changing_the_model_requires_a_reset(self):
        api.ingest(self.conn, self.cfg)
        with self.assertRaises(RuntimeError):
            api.ingest(self.conn, replace(self.cfg, embed_dim=128))

    def test_search_refuses_vectors_from_another_model(self):
        api.ingest(self.conn, self.cfg)
        with self.assertRaises(IndexStale):
            api.search(self.conn, replace(self.cfg, embed_dim=128), "Kafka")

    def test_a_query_that_matches_nothing_returns_nothing(self):
        api.ingest(self.conn, self.cfg)
        self.assertEqual(api.search(self.conn, self.cfg, "zanzibar quokka"), [])

    def test_explain_reports_both_ranks(self):
        api.ingest(self.conn, self.cfg)
        hits = api.search(self.conn, self.cfg, "Kafka operational cost", explain=True)
        self.assertIn("vector_rank", hits[0])
        self.assertIn("fts_rank", hits[0])
        self.assertGreaterEqual(hits[0]["vector_rank"], 1)


if __name__ == "__main__":
    unittest.main()
