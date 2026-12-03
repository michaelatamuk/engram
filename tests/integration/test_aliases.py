import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class AliasSearchTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)

        vault = root / "vault"
        vault.mkdir()
        (vault / "kube.md").write_text(
            "# Cluster\n\nWe run kubernetes in three regions.",
            encoding="utf-8",
        )

        self.aliases = root / "aliases.toml"
        self.aliases.write_text('[aliases]\nk8s = ["kubernetes"]\n', encoding="utf-8")

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            aliases=self.aliases,
            rewrite="rules",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_an_alias_finds_the_canonical_term(self):
        hits = api.search(self.conn, self.cfg, "k8s")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["path"], "kube.md")

    def test_without_the_alias_the_term_is_not_found(self):
        cfg = replace(self.cfg, aliases=self._tmp.name + "/missing.toml")
        hits = api.search(self.conn, cfg, "k8s")
        self.assertNotIn("kube.md", [hit["path"] for hit in hits])

    def test_rewrite_can_be_switched_off(self):
        cfg = replace(self.cfg, rewrite="off")
        hits = api.search(self.conn, cfg, "k8s")
        self.assertNotIn("kube.md", [hit["path"] for hit in hits])

    def test_a_stopword_heavy_question_still_finds_the_note(self):
        hits = api.search(self.conn, self.cfg, "how do I run kubernetes")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["path"], "kube.md")


if __name__ == "__main__":
    unittest.main()
