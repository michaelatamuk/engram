import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.store import sqlite

NOW = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)


class NotifyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        (vault / "notes").mkdir(parents=True)
        (vault / "memory").mkdir()
        (vault / "inbox" / "meetings").mkdir(parents=True)
        (vault / "inbox" / "meetings" / "review.md").write_text(
            "---\n"
            "type: meeting\n"
            "summary: Design review\n"
            "start: 2026-12-05T14:00:00Z\n"
            "location: Room 4\n"
            "status: confirmed\n"
            "---\nBody.\n",
            encoding="utf-8",
        )
        (vault / "notes" / "plan.md").write_text(
            "# Plan\n\n"
            "- [ ] overdue task @due(2026-12-04)\n"
            "- [ ] today task @due(2026-12-05)\n"
            "- [ ] far task @due(2027-01-01)",
            encoding="utf-8",
        )
        (vault / "memory" / "birthday.md").write_text(
            "---\ntype: memory\nremind: 12-07\n---\nMy birthday is Dec 7.",
            encoding="utf-8",
        )
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_notify_selects_overdue_today_and_coming_up(self):
        text = api.notify_text(self.conn, self.cfg, now=NOW)

        self.assertIn("Overdue: overdue task", text)
        self.assertIn("Today: today task", text)
        self.assertIn("Coming up: My birthday is Dec 7.", text)
        self.assertIn("Today 14:00: Design review (Room 4)", text)
        self.assertNotIn("far task", text)

    def test_notify_with_nothing_due(self):
        empty = Path(self._tmp.name) / "empty"
        empty.mkdir()
        cfg = replace(
            self.cfg,
            vault=empty,
            db_path=empty / "index.db",
        )
        conn = sqlite.connect(cfg.db_path)
        try:
            text = api.notify_text(conn, cfg, now=NOW)
        finally:
            conn.close()
        self.assertIn("Nothing due today", text)


if __name__ == "__main__":
    unittest.main()
