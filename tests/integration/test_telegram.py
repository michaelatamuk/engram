import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import config
from engram.interfaces import telegram


class FakeTransport:
    def __init__(self, updates: list[dict]) -> None:
        self.updates = updates
        self.sent: list[tuple[int, str]] = []
        self.offsets: list[int | None] = []

    def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]:
        self.offsets.append(offset)
        return self.updates

    def send_message(self, chat_id: int, text: str) -> None:
        self.sent.append((chat_id, text))


def update(update_id: int, text: str, chat_id: int = 42) -> dict:
    return {
        "update_id": update_id,
        "message": {"chat": {"id": chat_id}, "text": text},
    }


class TelegramTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_text_is_captured_and_confirmed(self):
        transport = FakeTransport([update(1, "The banana protocol rotates keys.")])

        telegram.run(self.cfg, "token", transport=transport, once=True)

        self.assertEqual(len(transport.sent), 1)
        chat_id, reply = transport.sent[0]
        self.assertEqual(chat_id, 42)
        self.assertIn("Saved to inbox/", reply)
        self.assertEqual(len(list((self.cfg.vault / "inbox").glob("*.md"))), 1)

    def test_a_second_identical_message_is_a_duplicate(self):
        transport = FakeTransport(
            [update(1, "Same text."), update(2, "Same text.")]
        )

        telegram.run(self.cfg, "token", transport=transport, once=True)

        self.assertEqual(transport.sent[1][1], "Already saved.")

    def test_empty_message_gets_guidance(self):
        chat_id, reply = telegram.handle_update(update(1, ""), self.cfg)
        self.assertEqual(chat_id, 42)
        self.assertIn("Send text or a link", reply)

    def test_offset_advances_past_handled_updates(self):
        transport = FakeTransport([update(7, "first"), update(9, "second")])

        next_offset = telegram.drain(transport, self.cfg, None)

        self.assertEqual(next_offset, 10)


if __name__ == "__main__":
    unittest.main()
