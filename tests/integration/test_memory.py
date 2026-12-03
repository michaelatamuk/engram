import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.store import sqlite
from engram.store.sqlite import memory as memory_store

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "eval" / "entities.yaml"


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()

        (vault / "protocol.md").write_text(
            "---\ntags: [ops]\ncreated: 2026-01-10\n---\n"
            "# Banana Protocol\n\nThe Banana Protocol rotates keys. Ops owns it.",
            encoding="utf-8",
        )
        (vault / "other.md").write_text(
            "# Other\n\nNothing relevant here.", encoding="utf-8"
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
            entities="deterministic",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_ingest_records_events(self):
        events = memory_store.recent_events(self.conn, 10)
        kinds = [row["kind"] for row in events]
        self.assertIn("note.added", kinds)
        self.assertIn("protocol.md", [row["ref"] for row in events])

    def test_memory_returns_a_timeline(self):
        record = api.memory(self.conn, self.cfg, "banana protocol")

        self.assertIsNotNone(record)
        self.assertEqual(record["name"], "banana protocol")
        self.assertGreater(record["salience"], 0)
        self.assertEqual(record["mentions"][0]["path"], "protocol.md")

    def test_tags_become_entities(self):
        names = [row["name"] for row in api.entities(self.conn, self.cfg)]
        self.assertIn("ops", names)
        self.assertIn("banana protocol", names)

    def test_rebuild_is_idempotent(self):
        first = api.rebuild_entities(self.conn, self.cfg)
        second = api.rebuild_entities(self.conn, self.cfg)
        self.assertEqual(first, second)

    def test_deleting_a_note_removes_its_mentions(self):
        (self.cfg.vault / "protocol.md").unlink()
        api.ingest(self.conn, self.cfg)

        record = api.memory(self.conn, self.cfg, "banana protocol")
        self.assertEqual(record["mentions"], [])

    def test_unknown_entity_returns_none(self):
        self.assertIsNone(api.memory(self.conn, self.cfg, "nothing like this"))

    def test_entity_extraction_meets_the_precision_target(self):
        result = api.evaluate_entities(self.cfg, FIXTURE)
        self.assertEqual(result["cases"], 20)
        self.assertGreaterEqual(result["precision"], 0.8)

    def test_llm_extraction_is_used_when_configured(self):
        cfg = replace(self.cfg, entities="llm")
        with patch("engram.providers.llm.chat", return_value="banana protocol\nops") as chat:
            api.rebuild_entities(self.conn, cfg)

        chat.assert_called()
        names = [row["name"] for row in api.entities(self.conn, cfg)]
        self.assertIn("banana protocol", names)

    def test_llm_failure_falls_back_to_the_rules(self):
        cfg = replace(self.cfg, entities="llm")
        with patch("engram.providers.llm.chat", side_effect=RuntimeError("down")):
            api.rebuild_entities(self.conn, cfg)

        names = [row["name"] for row in api.entities(self.conn, cfg)]
        self.assertIn("banana protocol", names)


if __name__ == "__main__":
    unittest.main()
