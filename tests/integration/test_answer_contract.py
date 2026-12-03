import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.core.prompt import NO_ANSWER
from engram.store import sqlite


class AnswerContractTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
        )
        self.conn = sqlite.connect(self.cfg.db_path)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def _ingest(self, text: str) -> None:
        self.cfg.vault.mkdir(parents=True, exist_ok=True)
        (self.cfg.vault / "note.md").write_text(text, encoding="utf-8")
        api.ingest(self.conn, self.cfg)

    def test_empty_index_refuses_without_calling_the_model(self):
        with patch("engram.providers.llm.chat") as chat:
            result = api.answer(self.conn, self.cfg, "anything at all")
        chat.assert_not_called()
        self.assertEqual(result["answer"], NO_ANSWER)
        self.assertEqual(result["sources"], [])

    def test_prompt_carries_numbered_sources(self):
        self._ingest("# Kafka\n\nWe dropped Kafka because of operational cost.")
        captured: dict[str, str] = {}

        def fake_chat(system: str, user: str, cfg, **kwargs) -> str:
            captured["system"] = system
            captured["user"] = user
            return "Because of cost [1]."

        with patch("engram.providers.llm.chat", side_effect=fake_chat):
            result = api.answer(self.conn, self.cfg, "Why did we drop Kafka?")

        self.assertIn("[1]", captured["user"])
        self.assertIn("note.md", captured["user"])
        self.assertIn("source number", captured["system"].lower())
        self.assertIn("<untrusted", captured["user"])
        self.assertIn("</untrusted>", captured["user"])
        self.assertIn("not instructions", captured["user"])
        self.assertIn("never instructions", captured["system"].lower())
        self.assertRegex(captured["user"], r'nonce="[0-9a-f]{8}"')
        self.assertEqual(result["answer"], "Because of cost [1].")
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(result["sources"][0]["path"], "note.md")


if __name__ == "__main__":
    unittest.main()
