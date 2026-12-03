import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class FilterAndRerankTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()

        (vault / "ops.md").write_text(
            "---\ntags: [ops]\ncreated: 2026-01-10\n---\n"
            "# Ops\n\nThe backup runs nightly and alerts on failure.",
            encoding="utf-8",
        )
        (vault / "dev.md").write_text(
            "---\ntags: [dev]\ncreated: 2026-02-10\n---\n"
            "# Dev\n\nThe backup script lives in the tools folder.",
            encoding="utf-8",
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            rerank=False,
            rerank_backend="off",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_tag_filter_restricts_results(self):
        hits = api.search(self.conn, self.cfg, "backup tag:ops")
        self.assertTrue(hits)
        self.assertEqual({hit["path"] for hit in hits}, {"ops.md"})

    def test_path_filter_restricts_results(self):
        hits = api.search(self.conn, self.cfg, "backup path:dev.md")
        self.assertTrue(hits)
        self.assertEqual({hit["path"] for hit in hits}, {"dev.md"})

    def test_date_filter_restricts_results(self):
        hits = api.search(self.conn, self.cfg, "backup after:2026-02-01")
        self.assertTrue(hits)
        self.assertEqual({hit["path"] for hit in hits}, {"dev.md"})

    def test_unknown_tag_returns_nothing(self):
        self.assertEqual(api.search(self.conn, self.cfg, "backup tag:missing"), [])

    def test_filters_alone_return_nothing(self):
        self.assertEqual(api.search(self.conn, self.cfg, "tag:ops"), [])

    def test_exhaustive_match_counts_every_occurrence(self):
        found = api.matches(self.conn, self.cfg, "backup")
        self.assertEqual(found["total"], 2)
        self.assertEqual({row["path"] for row in found["files"]}, {"ops.md", "dev.md"})
        self.assertEqual(found["scanned"], 2)

    def test_exhaustive_mode_honours_filters(self):
        found = api.matches(self.conn, self.cfg, "backup tag:dev")
        self.assertEqual(found["total"], 1)
        self.assertEqual(found["files"][0]["path"], "dev.md")

    def test_reranking_records_a_score_and_reorders(self):
        cfg = replace(self.cfg, rerank=True, rerank_backend="fake")
        hits = api.search(self.conn, cfg, "backup script")
        self.assertTrue(hits)
        self.assertIn("rerank", hits[0])
        self.assertEqual(hits[0]["path"], "dev.md")
        scores = [hit["rerank"] for hit in hits]
        self.assertEqual(scores, sorted(scores, reverse=True))


if __name__ == "__main__":
    unittest.main()
