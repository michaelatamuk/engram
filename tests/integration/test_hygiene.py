import os
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class HygieneTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()
        (vault / "a.md").write_text("# A\n\nSee [[b]].", encoding="utf-8")
        (vault / "b.md").write_text("# B\n\nbody", encoding="utf-8")
        (vault / "orphan.md").write_text("# Orphan\n\nnobody links here", encoding="utf-8")
        (vault / "broken.md").write_text("# Broken\n\nSee [[missing]].", encoding="utf-8")
        (vault / "dup-one.md").write_text("# One\n\nsame body", encoding="utf-8")
        (vault / "dup-two.md").write_text("# Two\n\nsame body", encoding="utf-8")
        old = time.time() - 200 * 86_400
        os.utime(vault / "orphan.md", (old, old))
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
            memory=True,
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)
        api.propose(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_report_finds_each_seeded_issue(self):
        report = api.hygiene(self.conn, self.cfg, stale_days=90)
        self.assertGreaterEqual(report["counts"]["duplicates"], 1)
        self.assertGreaterEqual(report["counts"]["broken_links"], 1)
        self.assertIn("orphan.md", report["orphans"])
        self.assertIn("orphan.md", [item["path"] for item in report["stale"]])


if __name__ == "__main__":
    unittest.main()
