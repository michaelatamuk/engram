import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.store import sqlite


class ContradictionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()

        (vault / "one.md").write_text(
            "# One\n\nAtlas Search is enabled everywhere.", encoding="utf-8"
        )
        (vault / "two.md").write_text(
            "# Two\n\nAtlas Search is disabled everywhere.", encoding="utf-8"
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
            memory=True,
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_judge_understands_yes(self):
        with patch("engram.providers.llm.chat", return_value="YES, they conflict"):
            self.assertTrue(api.judge_contradiction(self.cfg, "a", "b"))

    def test_judge_understands_no(self):
        with patch("engram.providers.llm.chat", return_value="No."):
            self.assertFalse(api.judge_contradiction(self.cfg, "a", "b"))

    def test_pairs_of_mentions_are_compared(self):
        with patch("engram.providers.llm.chat", return_value="yes"):
            found = api.contradictions(self.conn, self.cfg)

        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["entity"], "atlas search")
        self.assertEqual({found[0]["a"]["path"], found[0]["b"]["path"]}, {"one.md", "two.md"})

    def test_a_model_failure_stops_quietly(self):
        with patch("engram.providers.llm.chat", side_effect=RuntimeError("down")):
            found = api.contradictions(self.conn, self.cfg)

        self.assertEqual(found, [])

    def test_eval_scores_a_labelled_file(self):
        fixture = Path(self._tmp.name) / "pairs.yaml"
        fixture.write_text(
            "- a: 'x is on'\n  b: 'x is off'\n  contradiction: true\n",
            encoding="utf-8",
        )
        with patch("engram.providers.llm.chat", return_value="yes"):
            result = api.evaluate_contradictions(self.cfg, fixture)

        self.assertEqual(result["precision"], 1.0)
        self.assertEqual(result["cases"], 1)


if __name__ == "__main__":
    unittest.main()
