import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import Conflict
from engram.store import sqlite


class NotesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.vault = root / "vault"
        self.vault.mkdir()

        (self.vault / "a.md").write_text(
            "# A\n\nSee [[target]] and [[missing]] for details.", encoding="utf-8"
        )
        (self.vault / "target.md").write_text("# Target\n\nbody", encoding="utf-8")

        self.cfg = replace(
            config.load(home=root),
            vault=self.vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
            memory=True,
            revisions_keep=5,
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_backlinks_resolve_by_name(self):
        rows = api.backlinks(self.conn, "notes/target.md")
        # The link says [[target]]; the note is called target.md.
        self.assertTrue(any(row["src"] == "a.md" for row in rows))

    def test_outgoing_links_are_stored(self):
        dsts = [row["dst"] for row in api.outgoing(self.conn, "a.md")]
        self.assertEqual(dsts, ["missing", "target"])

    def test_broken_links_are_reported(self):
        broken = api.broken_links(self.conn, self.cfg)
        self.assertEqual([row["dst"] for row in broken], ["missing"])

    def test_creating_the_missing_note_fixes_the_link(self):
        (self.vault / "missing.md").write_text("# Missing\n\nfound", encoding="utf-8")
        api.ingest(self.conn, self.cfg)

        self.assertEqual(api.broken_links(self.conn, self.cfg), [])

    def test_rename_rewrites_inbound_links(self):
        (self.vault / "target.md").rename(self.vault / "renamed.md")
        api.ingest(self.conn, self.cfg)

        self.assertTrue(
            any(row["src"] == "a.md" for row in api.backlinks(self.conn, "renamed.md"))
        )
        self.assertEqual(api.backlinks(self.conn, "target.md"), [])

    def test_revisions_accumulate_and_restore(self):
        (self.vault / "target.md").write_text("# Target\n\nsecond version", "utf-8")
        api.ingest(self.conn, self.cfg)

        history = api.history(self.cfg, "target.md")
        self.assertEqual(len(history), 2)

        oldest = history[-1]
        api.restore_revision(self.cfg, "target.md", oldest["sha"])
        text = (self.vault / "target.md").read_text(encoding="utf-8")
        self.assertIn("body", text)

    def test_delete_moves_to_trash_and_back(self):
        result = api.delete_note(self.cfg, "target.md")

        self.assertTrue((self.vault / ".engram-trash" / result["trashed"]).is_file())
        self.assertEqual(api.trashed(self.cfg), [result["trashed"]])
        self.assertEqual(sqlite.counts(self.conn)["files"], 1)

        restored = api.undelete(self.cfg, "target")
        self.assertEqual(restored["path"], "target.md")
        self.assertTrue((self.vault / "target.md").is_file())

    def test_trash_is_excluded_from_the_index(self):
        api.delete_note(self.cfg, "target.md")
        api.ingest(self.conn, self.cfg)
        self.assertEqual(sqlite.counts(self.conn)["files"], 1)

    def test_write_note_requires_the_expected_hash(self):
        target = self.vault / "target.md"
        original = target.read_text(encoding="utf-8")

        with self.assertRaises(Conflict):
            api.write_note(self.cfg, "target.md", "new text", expected_sha="wrong")

        self.assertEqual(target.read_text(encoding="utf-8"), original)

    def test_write_note_is_indexed_immediately(self):
        api.write_note(self.cfg, "new.md", "# New\n\nThe zephyr protocol.")

        hits = api.search(self.conn, self.cfg, "zephyr protocol")
        self.assertTrue(any(hit["path"] == "new.md" for hit in hits))


if __name__ == "__main__":
    unittest.main()
