import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import Conflict, EngramError
from engram.store import sqlite
from engram.store.sqlite import meta as meta_store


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

    def test_rename_note_rewrites_the_markdown_text(self):
        (self.vault / "a.md").write_text(
            "See [[target#^block|T]] and ![[target]].",
            encoding="utf-8",
        )
        (self.vault / "target.md").write_text(
            "# Target\n\nA block. ^block", encoding="utf-8"
        )
        api.ingest(self.conn, self.cfg)

        api.rename_note(self.cfg, "target.md", "renamed.md")

        text = (self.vault / "a.md").read_text(encoding="utf-8")
        self.assertIn("[[renamed#^block|T]]", text)
        self.assertIn("![[renamed]]", text)
        self.assertFalse((self.vault / "target.md").exists())
        self.assertTrue((self.vault / "renamed.md").is_file())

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
        self.assertEqual(meta_store.counts(self.conn)["files"], 1)

        restored = api.undelete(self.cfg, "target")
        self.assertEqual(restored["path"], "target.md")
        self.assertTrue((self.vault / "target.md").is_file())

    def test_trash_is_excluded_from_the_index(self):
        api.delete_note(self.cfg, "target.md")
        api.ingest(self.conn, self.cfg)
        self.assertEqual(meta_store.counts(self.conn)["files"], 1)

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

    def test_highlight_survives_a_reindex(self):
        api.add_highlight(self.cfg, "a.md", "See target", "the key claim")
        api.ingest(self.conn, self.cfg)

        items = api.list_highlights(self.conn, "a.md")
        self.assertEqual(items[0]["quote"], "See target")
        self.assertEqual(items[0]["comment"], "the key claim")

    def test_highlight_requires_a_passage_and_a_note(self):
        with self.assertRaises(EngramError):
            api.add_highlight(self.cfg, "a.md", "   ")
        with self.assertRaises(EngramError):
            api.add_highlight(self.cfg, "nope.md", "text")

    def test_removing_a_highlight(self):
        result = api.add_highlight(self.cfg, "a.md", "See target")
        api.remove_highlight(self.cfg, result["id"])

        self.assertEqual(api.list_highlights(self.conn, "a.md"), [])

    def test_highlight_names_round_trip(self):
        result = api.add_highlight(self.cfg, "a.md", "See target")
        self.assertEqual(
            api.list_highlights(self.conn, "a.md")[0]["id"], result["id"]
        )
        api.remove_highlight(self.cfg, result["id"])
        self.assertEqual(api.list_highlights(self.conn, "a.md"), [])

    def test_neighbourhood_has_the_link_at_one_hop(self):
        result = api.neighbourhood(self.conn, self.cfg, "a.md", depth=1)
        paths = {node["path"] for node in result["nodes"]}

        self.assertEqual(paths, {"a.md", "target.md"})
        self.assertEqual(result["nodes"][0]["path"], "a.md")
        self.assertEqual(result["edges"], [{"source": "a.md", "target": "target.md"}])

    def test_graph_kill_switch_disables_the_explorer(self):
        off = replace(self.cfg, graph=False)

        self.assertTrue(api.graph(self.conn, off)["disabled"])
        self.assertTrue(api.neighbourhood(self.conn, off, "a.md")["disabled"])

    def test_bulk_tag_then_undo_restores_the_exact_note(self):
        before = (self.vault / "a.md").read_text(encoding="utf-8")
        result = api.bulk_notes(self.cfg, "tag", ["a.md"], "ops")

        self.assertEqual(result["changed"], 1)
        self.assertIn("ops", (self.vault / "a.md").read_text(encoding="utf-8"))

        api.undo_bulk(self.cfg, result["undo"])
        self.assertEqual(
            (self.vault / "a.md").read_text(encoding="utf-8"), before
        )

    def test_bulk_move_then_undo_puts_the_file_back(self):
        result = api.bulk_notes(self.cfg, "move", ["a.md"], "archive")

        self.assertTrue((self.vault / "archive" / "a.md").is_file())
        self.assertFalse((self.vault / "a.md").is_file())

        api.undo_bulk(self.cfg, result["undo"])
        self.assertTrue((self.vault / "a.md").is_file())
        self.assertFalse((self.vault / "archive" / "a.md").is_file())

    def test_bulk_delete_then_undo_restores_content(self):
        before = (self.vault / "a.md").read_text(encoding="utf-8")
        result = api.bulk_notes(self.cfg, "delete", ["a.md"])

        self.assertFalse((self.vault / "a.md").is_file())

        api.undo_bulk(self.cfg, result["undo"])
        self.assertEqual(
            (self.vault / "a.md").read_text(encoding="utf-8"), before
        )

    def test_undo_token_is_single_use(self):
        result = api.bulk_notes(self.cfg, "tag", ["a.md"], "ops")
        api.undo_bulk(self.cfg, result["undo"])

        with self.assertRaises(EngramError):
            api.undo_bulk(self.cfg, result["undo"])


if __name__ == "__main__":
    unittest.main()
