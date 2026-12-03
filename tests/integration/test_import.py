import json
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.parse.documents import evernote as enex
from engram.store import sqlite

ENEX = """<?xml version="1.0" encoding="UTF-8"?>
<en-export>
  <note>
    <title>Banana protocol</title>
    <content><![CDATA[<?xml version="1.0"?><en-note><div>Rotate keys hourly.</div>
    </en-note>]]></content>
    <tag>ops</tag>
    <tag>security</tag>
    <created>20260115T101500Z</created>
  </note>
  <note>
    <title>Second note</title>
    <content><![CDATA[<en-note><div>Plain body.</div></en-note>]]></content>
  </note>
</en-export>
"""


class ImporterTest(unittest.TestCase):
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

    def test_a_markdown_tree_is_copied_and_indexed(self):
        source = Path(self._tmp.name) / "export"
        (source / "sub").mkdir(parents=True)
        (source / "a.md").write_text("# A\n\nfirst", encoding="utf-8")
        (source / "sub" / "b.md").write_text("# B\n\nsecond", encoding="utf-8")

        result = api.import_folder(self.cfg, source, "imported/export")

        self.assertEqual(result["imported"], 2)
        self.assertTrue((self.cfg.vault / "imported/export/sub/b.md").is_file())

        conn = sqlite.connect(self.cfg.db_path)
        try:
            hits = api.search(conn, self.cfg, "second")
        finally:
            conn.close()
        self.assertTrue(hits)

    def test_importing_the_same_tree_twice_changes_nothing(self):
        source = Path(self._tmp.name) / "export"
        source.mkdir()
        (source / "a.md").write_text("# A\n\nfirst", encoding="utf-8")

        api.import_folder(self.cfg, source, "imported/export")
        second = api.import_folder(self.cfg, source, "imported/export")

        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["skipped"], 1)

    def test_enex_notes_are_parsed_with_tags(self):
        path = Path(self._tmp.name) / "export.enex"
        path.write_text(ENEX, encoding="utf-8")

        notes = enex.parse(path)

        self.assertEqual(len(notes), 2)
        self.assertEqual(notes[0]["title"], "Banana protocol")
        self.assertEqual(notes[0]["tags"], ["ops", "security"])

    def test_evernote_import_writes_and_indexes_notes(self):
        path = Path(self._tmp.name) / "export.enex"
        path.write_text(ENEX, encoding="utf-8")

        result = api.import_evernote(self.cfg, path)

        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["duplicates"], 0)
        captured = list((self.cfg.vault / "inbox").glob("*.md"))
        self.assertEqual(len(captured), 2)

    def test_evernote_import_is_idempotent(self):
        path = Path(self._tmp.name) / "export.enex"
        path.write_text(ENEX, encoding="utf-8")

        api.import_evernote(self.cfg, path)
        second = api.import_evernote(self.cfg, path)

        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["duplicates"], 2)

    def test_roam_pages_become_nested_markdown(self):
        path = Path(self._tmp.name) / "roam.json"
        path.write_text(
            json.dumps(
                [
                    {
                        "title": "Project Atlas",
                        "uid": "page1",
                        "children": [
                            {
                                "string": "Atlas Search replaced the index. #ops",
                                "children": [
                                    {"string": "Benchmark it. {{[[TODO]]}} #search"}
                                ],
                            },
                            {
                                "string": (
                                    "See [[Notes/Beta]], [[Missing]] and "
                                    "((abc123))."
                                )
                            },
                        ],
                    },
                    {
                        "title": "Notes/Beta",
                        "children": [{"string": "Beta page body."}],
                    },
                    {"title": "Empty page", "children": []},
                ]
            ),
            encoding="utf-8",
        )

        result = api.import_roam(self.cfg, path)

        self.assertEqual(result["imported"], 3)
        self.assertEqual(result["unresolved_refs"], 1)
        self.assertEqual(result["unresolved_links"], 1)
        note = (self.cfg.vault / "inbox/roam/project-atlas.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("roam_uid: page1", note)
        self.assertIn("- Atlas Search replaced the index.", note)
        self.assertIn("  - [ ] Benchmark it.", note)
        self.assertIn("[[inbox/roam/notes-beta|Notes/Beta]]", note)
        self.assertIn("[[Missing]]", note)
        self.assertIn("((abc123))", note)
        self.assertIn("- ops", note)
        self.assertIn("- search", note)

    def test_roam_import_is_idempotent(self):
        path = Path(self._tmp.name) / "roam.json"
        path.write_text(
            json.dumps({"pages": [{"title": "Once", "children": []}]}),
            encoding="utf-8",
        )

        api.import_roam(self.cfg, path)
        second = api.import_roam(self.cfg, path)

        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["skipped"], 1)

    def test_roam_rejects_bad_json_and_escaping_targets(self):
        path = Path(self._tmp.name) / "roam.json"
        path.write_text("not json", encoding="utf-8")
        with self.assertRaises(EngramError):
            api.import_roam(self.cfg, path)

        path.write_text("[]", encoding="utf-8")
        with self.assertRaises(EngramError):
            api.import_roam(self.cfg, path, "../escape")

    def test_html_imports_text_and_local_images(self):
        source = Path(self._tmp.name) / "apple"
        (source / "attachments").mkdir(parents=True)
        (source / "attachments" / "pic.png").write_bytes(b"png")
        (source / "Note.html").write_text(
            "<html><head><title>Fallback</title></head><body>"
            "<h1>My Note</h1><p>Hello <b>world</b></p>"
            "<img src='attachments/pic.png'>"
            "</body></html>",
            encoding="utf-8",
        )

        result = api.import_html_notes(self.cfg, source)

        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["attachments"], 1)
        note = (self.cfg.vault / "inbox/apple/my-note.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("# My Note", note)
        self.assertIn("Hello world", note)
        self.assertIn("![pic.png](attachments/my-note/pic.png)", note)
        self.assertTrue(
            (self.cfg.vault / "attachments/my-note/pic.png").is_file()
        )

    def test_html_zip_import_is_idempotent(self):
        path = Path(self._tmp.name) / "apple.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(
                "Note.html", "<html><body><h1>Zipped</h1><p>Body</p></body></html>"
            )

        api.import_html_notes(self.cfg, path)
        second = api.import_html_notes(self.cfg, path)

        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["skipped"], 1)


if __name__ == "__main__":
    unittest.main()
