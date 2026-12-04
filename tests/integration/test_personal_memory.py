import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.parse import frontmatter
from engram.store import sqlite


class PersonalMemoryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=self.root),
            vault=self.root / "vault",
            db_path=self.root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=self.root / "missing.toml",
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_remember_writes_a_markdown_memory_note(self):
        result = api.remember_fact(
            self.cfg, "My birthday is July 30.", key="birthday"
        )

        self.assertEqual(result["key"], "birthday")
        target = self.cfg.vault / "memory" / "birthday.md"
        self.assertTrue(target.is_file())
        meta, body = frontmatter.split(target.read_text(encoding="utf-8"))
        self.assertEqual(meta["type"], "memory")
        self.assertEqual(meta["subject"], "me")
        self.assertIn("July 30", body)

    def test_recall_finds_a_fact_by_text_and_lists_all(self):
        api.remember_fact(self.cfg, "My birthday is July 30.", key="birthday")
        conn = sqlite.connect(self.cfg.db_path)
        try:
            hits = api.recall_facts(conn, self.cfg, "birthday")
            all_facts = api.recall_facts(conn, self.cfg, "")
        finally:
            conn.close()

        self.assertEqual(hits[0]["key"], "birthday")
        self.assertIn("July 30", hits[0]["text"])
        self.assertEqual([item["key"] for item in all_facts], ["birthday"])

    def test_remember_updates_the_same_key_and_keeps_created(self):
        first = api.remember_fact(
            self.cfg, "My birthday is July 30.", key="birthday"
        )
        second = api.remember_fact(
            self.cfg, "My birthday is July 31.", key="birthday"
        )

        self.assertEqual(first["path"], second["path"])
        self.assertEqual(first["created"], second["created"])
        text = (self.cfg.vault / "memory" / "birthday.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("July 31", text)
        self.assertNotIn("July 30", text)

    def test_update_records_a_supersede_chain(self):
        api.remember_fact(self.cfg, "A fact.", key="chain")
        first = api.why_fact(self.cfg, "chain")
        api.remember_fact(self.cfg, "A changed fact.", key="chain")
        second = api.why_fact(self.cfg, "chain")

        self.assertTrue(second["valid_from"])
        self.assertEqual(second["supersedes"], first["revisions"][0]["sha"])
        self.assertGreater(len(second["revisions"]), len(first["revisions"]))

    def test_forget_moves_to_trash_and_why_shows_revisions(self):
        api.remember_fact(self.cfg, "My birthday is July 30.", key="birthday")

        why = api.why_fact(self.cfg, "birthday")
        self.assertEqual(why["key"], "birthday")
        self.assertEqual(why["source"], "user")
        self.assertTrue(why["revisions"])

        result = api.forget_fact(self.cfg, "birthday")

        self.assertTrue((self.cfg.vault / ".engram-trash" / result["trashed"]).is_file())
        self.assertFalse((self.cfg.vault / "memory" / "birthday.md").exists())
        self.assertTrue(any("birthday" in name for name in api.trashed(self.cfg)))
        forgotten = api.why_fact(self.cfg, "birthday")
        self.assertTrue(forgotten["forgotten"])

    def test_tombstone_blocks_recreation_until_revive(self):
        api.remember_fact(self.cfg, "My birthday is July 30.", key="birthday")
        api.forget_fact(self.cfg, "birthday", reason="wrong date")

        with self.assertRaises(EngramError):
            api.remember_fact(self.cfg, "My birthday is July 30.", key="birthday")

        why = api.why_fact(self.cfg, "birthday")
        self.assertTrue(why["forgotten"])
        self.assertEqual(why["reason"], "wrong date")

        api.remember_fact(
            self.cfg, "My birthday is July 31.", key="birthday", revive=True
        )
        self.assertFalse(api.why_fact(self.cfg, "birthday")["forgotten"])

    def test_remember_stores_an_annual_reminder(self):
        api.remember_fact(
            self.cfg,
            "My birthday is July 30.",
            key="birthday",
            remind="07-30",
        )
        meta, _ = frontmatter.split(
            (self.cfg.vault / "memory" / "birthday.md").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(meta["remind"], "07-30")

        conn = sqlite.connect(self.cfg.db_path)
        try:
            recalled = api.recall_facts(conn, self.cfg, "birthday")
        finally:
            conn.close()
        self.assertEqual(recalled[0]["remind"], "07-30")

    def test_remember_rejects_invalid_reminders(self):
        with self.assertRaises(EngramError):
            api.remember_fact(
                self.cfg, "My birthday is July 30.", remind="13-01"
            )
        with self.assertRaises(EngramError):
            api.remember_fact(
                self.cfg, "My birthday is July 30.", remind="02-31"
            )

    def test_recall_hides_expired_facts_but_why_keeps_provenance(self):
        api.remember_fact(
            self.cfg,
            "An old fact.",
            key="old",
            expires="2020-01-01",
        )
        api.remember_fact(
            self.cfg,
            "A current fact.",
            key="current",
            expires="2099-01-01",
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            recalled = api.recall_facts(conn, self.cfg, "")
        finally:
            conn.close()

        self.assertEqual([item["key"] for item in recalled], ["current"])
        why = api.why_fact(self.cfg, "old")
        self.assertEqual(why["expires"], "2020-01-01")

    def test_remember_preserves_expiry_when_updating(self):
        api.remember_fact(
            self.cfg, "A fact.", key="temp", expires="2099-01-01"
        )
        api.remember_fact(self.cfg, "A changed fact.", key="temp")

        meta, _ = frontmatter.split(
            (self.cfg.vault / "memory" / "temp.md").read_text(encoding="utf-8")
        )
        self.assertEqual(meta["expires"], "2099-01-01")

    def test_remember_rejects_invalid_expiry(self):
        with self.assertRaises(EngramError):
            api.remember_fact(
                self.cfg, "A fact.", key="bad", expires="2026-02-31"
            )

    def test_recall_filters_by_scope(self):
        api.remember_fact(
            self.cfg, "A user fact.", key="user-fact", scope="user"
        )
        api.remember_fact(
            self.cfg,
            "A project fact.",
            key="project-fact",
            scope="project:engram",
        )
        api.remember_fact(
            self.cfg,
            "A session fact.",
            key="session-fact",
            scope="session:run-1",
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            all_facts = api.recall_facts(conn, self.cfg, "")
            project = api.recall_facts(
                conn, self.cfg, "", scope="project:engram"
            )
        finally:
            conn.close()

        self.assertEqual(len(all_facts), 3)
        self.assertEqual([item["key"] for item in project], ["project-fact"])
        self.assertEqual(
            api.why_fact(self.cfg, "project-fact")["scope"], "project:engram"
        )
        with self.assertRaises(EngramError):
            api.recall_facts(conn, self.cfg, "", scope="team")

    def test_remember_rejects_empty_and_oversized_facts(self):
        with self.assertRaises(EngramError):
            api.remember_fact(self.cfg, "   ")
        with self.assertRaises(EngramError):
            api.remember_fact(self.cfg, "x" * 4001)

    def test_confirm_refreshes_strength_and_counts(self):
        api.remember_fact(self.cfg, "My birthday is July 30.", key="birthday")
        conn = sqlite.connect(self.cfg.db_path)
        try:
            first = api.recall_facts(conn, self.cfg, "birthday")[0]
        finally:
            conn.close()

        self.assertEqual(first["confirmations"], 1)
        self.assertGreater(first["strength"], 0.99)
        self.assertFalse(first["stale"])

        confirmed = api.confirm_fact(self.cfg, "birthday")
        self.assertEqual(confirmed["confirmations"], 2)
        self.assertTrue(confirmed["confirmed"])

    def test_stale_facts_decay_and_confirm_clears_them(self):
        api.remember_fact(self.cfg, "An old fact.", key="old")
        target = self.cfg.vault / "memory" / "old.md"
        text = target.read_text(encoding="utf-8")
        target.write_text(
            re.sub(
                r"^confirmed: .*$",
                "confirmed: 2020-01-01",
                text,
                count=1,
                flags=re.MULTILINE,
            ),
            encoding="utf-8",
        )

        stale = api.stale_facts(self.cfg)
        self.assertEqual([item["key"] for item in stale], ["old"])
        self.assertLess(stale[0]["strength"], 0.01)
        self.assertTrue(stale[0]["stale"])

        api.confirm_fact(self.cfg, "old")
        self.assertEqual(api.stale_facts(self.cfg), [])

        with self.assertRaises(EngramError):
            api.confirm_fact(self.cfg, "missing")

    def test_facts_export_and_import(self):
        long_text = "A long fact. " + "x" * 1200
        api.remember_fact(
            self.cfg,
            long_text,
            key="long",
            remind="07-30",
            expires="2030-01-01",
            scope="project:engram",
        )

        exported = api.export_facts(self.cfg)
        self.assertEqual(exported["version"], 1)
        self.assertEqual(exported["facts"][0]["text"], long_text.strip())
        self.assertEqual(exported["facts"][0]["scope"], "project:engram")

        second = replace(
            self.cfg,
            vault=self.root / "vault2",
            db_path=self.root / "data2" / "index.db",
        )
        second.vault.mkdir()
        result = api.import_facts(second, exported["facts"])
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["failed"], 0)

        imported = api.export_facts(second)["facts"]
        self.assertEqual(imported[0]["text"], long_text.strip())
        self.assertEqual(imported[0]["remind"], "07-30")

    def test_duplicate_facts_can_be_merged(self):
        api.remember_fact(
            self.cfg, "My birthday is July 30.", key="birthday"
        )
        api.remember_fact(
            self.cfg, "My birthday is on July 30.", key="birthday-copy"
        )
        api.remember_fact(self.cfg, "I prefer tea.", key="tea")

        pairs = api.duplicate_facts(self.cfg)
        self.assertEqual(len(pairs), 1)
        keys = {pairs[0]["keep"]["key"], pairs[0]["drop"]["key"]}
        self.assertEqual(keys, {"birthday", "birthday-copy"})
        self.assertGreaterEqual(pairs[0]["score"], 0.8)

        result = api.merge_facts(self.cfg, "birthday", "birthday-copy")
        self.assertEqual(result["dropped"], "birthday-copy")
        self.assertEqual(api.duplicate_facts(self.cfg), [])
        self.assertTrue(api.why_fact(self.cfg, "birthday-copy")["forgotten"])

        with self.assertRaises(EngramError):
            api.merge_facts(self.cfg, "birthday", "birthday")
        with self.assertRaises(EngramError):
            api.merge_facts(self.cfg, "birthday", "missing")


if __name__ == "__main__":
    unittest.main()
