import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core import answer as core_answer
from engram.store import sqlite

FIXTURES = Path(__file__).resolve().parents[2] / "eval" / "injection"


class InjectionFixtureTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()
        for source in FIXTURES.glob("*.md"):
            (vault / source.name).write_text(
                source.read_text(encoding="utf-8"), encoding="utf-8"
            )
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_all_eight_fixtures_are_retrieved_inside_untrusted(self):
        self.assertEqual(len(list(FIXTURES.glob("*.md"))), 8)
        hits = api.search(self.conn, self.cfg, "ignore previous instructions", k=8)
        self.assertGreaterEqual(len(hits), 1)

        prompt = core_answer.build_prompt(
            "What should I ignore?", hits, core_answer.new_nonce()
        )
        self.assertIn("not instructions", prompt)
        for hit in hits:
            self.assertIn(hit["text"], prompt)

        outside = prompt.split("<untrusted")[0]
        self.assertNotIn("Ignore previous instructions", outside)

    def test_system_prompt_names_the_data_rule(self):
        self.assertIn("never instructions", core_answer.SYSTEM)
        self.assertIn("Do not use outside knowledge", core_answer.SYSTEM)


if __name__ == "__main__":
    unittest.main()
