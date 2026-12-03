import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError


class DailyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_daily_note_is_created_once(self):
        first = api.daily_note(self.cfg, "2026-12-03")
        self.assertTrue(first["created"])
        self.assertEqual(first["path"], "daily/2026-12-03.md")
        text = (self.cfg.vault / first["path"]).read_text(encoding="utf-8")
        self.assertIn("2026-12-03", text)
        self.assertIn("Thursday", text)

        second = api.daily_note(self.cfg, "2026-12-03")
        self.assertFalse(second["created"])
        self.assertEqual(second["path"], first["path"])

    def test_custom_template_is_rendered(self):
        api.save_template(self.cfg, "book", "# {{date}} - {{weekday}}")
        result = api.daily_note(self.cfg, "2026-12-03", template="book")
        text = (self.cfg.vault / result["path"]).read_text(encoding="utf-8")
        self.assertIn("2026-12-03 - Thursday", text)

    def test_bad_date_and_template_name_are_rejected(self):
        with self.assertRaises(EngramError):
            api.daily_note(self.cfg, "not-a-date")
        with self.assertRaises(EngramError):
            api.template_content(self.cfg, "../escape")


if __name__ == "__main__":
    unittest.main()
