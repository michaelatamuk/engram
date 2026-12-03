import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.store import sqlite


class VerifyAndExtractTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()
        (vault / "note.md").write_text(
            "# Atlas\n\nWe chose SQLite with WAL for the index.\n"
            "The trade-off is a single writer.",
            encoding="utf-8",
        )
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_verify_lists_unsupported_sentences(self):
        hits = api.search(self.conn, self.cfg, "sqlite", k=3)
        with patch("engram.providers.llm.chat", return_value="The index is fast.\n"):
            result = api.verify_answer(self.cfg, "The index is fast.", hits)

        self.assertEqual(result["unsupported"], ["The index is fast."])

    def test_verify_accepts_none(self):
        hits = api.search(self.conn, self.cfg, "sqlite", k=3)
        with patch("engram.providers.llm.chat", return_value="NONE"):
            result = api.verify_answer(self.cfg, "We chose SQLite.", hits)

        self.assertEqual(result["unsupported"], [])

    def test_extract_table_fills_columns(self):
        with patch(
            "engram.providers.llm.chat",
            return_value='{"decision": "SQLite with WAL", "tradeoff": "single writer"}',
        ):
            result = api.extract_table(
                self.cfg, ["note.md"], ["decision", "tradeoff"]
            )

        self.assertEqual(result["columns"], ["decision", "tradeoff"])
        self.assertEqual(result["rows"][0]["values"]["decision"], "SQLite with WAL")
        self.assertEqual(result["rows"][0]["values"]["tradeoff"], "single writer")

    def test_extract_table_degrades_on_bad_json(self):
        with patch("engram.providers.llm.chat", return_value="I cannot do that."):
            result = api.extract_table(self.cfg, ["note.md"], ["decision"])

        self.assertEqual(result["rows"][0]["values"]["decision"], "N/A")


if __name__ == "__main__":
    unittest.main()
