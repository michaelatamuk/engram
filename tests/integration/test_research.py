import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class ResearchTest(unittest.TestCase):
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
        self.cfg.vault.mkdir(parents=True)
        (self.cfg.vault / "one.md").write_text(
            "# One\n\nalpha rollout notes", encoding="utf-8"
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)
        api.add_saved_search(self.cfg, "alpha", "alpha", "daily")

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_a_run_writes_one_note_and_does_not_repeat_items(self):
        first = api.run_research(self.cfg, "alpha", force=True)

        self.assertEqual(len(first), 1)
        text = (self.cfg.vault / first[0]["path"]).read_text(encoding="utf-8")
        self.assertIn("[[one]]", text)

        second = api.run_research(self.cfg, "alpha", force=True)
        self.assertEqual(second, [])

        (self.cfg.vault / "two.md").write_text(
            "# Two\n\nanother alpha idea", encoding="utf-8"
        )
        api.ingest(self.conn, self.cfg)
        third = api.run_research(self.cfg, "alpha", force=True)

        self.assertEqual(len(third), 1)
        self.assertEqual(third[0]["items"], 1)
        text = (self.cfg.vault / third[0]["path"]).read_text(encoding="utf-8")
        self.assertIn("[[two]]", text)

    def test_research_enters_the_proposal_queue(self):
        api.run_research(self.cfg, "alpha", force=True)
        rows = self.conn.execute(
            "SELECT kind, status FROM proposals WHERE kind = 'research'"
        ).fetchall()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
