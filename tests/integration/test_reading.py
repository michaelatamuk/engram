import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.application import clock
from engram.interfaces.web.contracts import Highlight, ReadingItem
from engram.store import sqlite


class ReadingTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=self.root),
            vault=self.root / "vault",
            db_path=self.root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=self.root / "missing.toml",
        )
        self.cfg.vault.mkdir(parents=True)
        self.note = "reading/2026-12-03-atlas.md"
        (self.cfg.vault / "reading").mkdir()
        (self.cfg.vault / self.note).write_text(
            "---\n"
            "url: https://example.com/atlas\n"
            "title: Atlas\n"
            "author: Ada\n"
            "saved: 2026-12-03T10:00:00+00:00\n"
            "status: unread\n"
            "tags: [reading]\n"
            "---\n"
            "# Atlas\n\nFirst paragraph about queues.\n\n"
            "Second paragraph with the key idea.\n",
            encoding="utf-8",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_reading_items_and_status(self):
        items = api.reading_items(self.conn, self.cfg)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "unread")
        self.assertEqual(items[0]["author"], "Ada")

        api.set_reading_status(self.cfg, self.note, "done")
        self.assertEqual(
            api.reading_items(self.conn, self.cfg)[0]["status"], "done"
        )

    def test_api_shapes_validate_against_pydantic(self):
        ReadingItem.model_validate(api.reading_items(self.conn, self.cfg)[0])
        api.add_highlight(self.cfg, self.note, "the key idea", "typed", 0, 12)
        Highlight.model_validate(api.highlight_all(self.conn)[0])

    def test_save_reading_stores_the_text_offline(self):
        with patch(
            "engram.parse.url.fetch",
            return_value=("Saved page", "The page body stays here."),
        ):
            result = api.save_reading(
                self.cfg, "https://example.com/saved", author="Grace"
            )

        text = (self.cfg.vault / result["path"]).read_text(encoding="utf-8")
        self.assertIn("The page body stays here.", text)
        self.assertIn("author: Grace", text)
        self.assertIn("status: unread", text)

    def test_highlight_is_searchable_with_its_comment(self):
        body = (self.cfg.vault / self.note).read_text(encoding="utf-8")
        quote = "the key idea"
        start = body.find(quote)
        result = api.add_highlight(
            self.cfg,
            self.note,
            quote,
            "zebra comment",
            start,
            start + len(quote),
        )

        hits = api.search(self.conn, self.cfg, "zebra comment")
        self.assertTrue(any(hit["path"] == self.note for hit in hits))
        self.assertEqual(api.list_highlights(self.conn, self.note)[0]["id"], result["id"])

    def test_reanchoring_before_inside_and_after_edits(self):
        meta, body = __import__("engram.parse.documents.frontmatter", fromlist=["split"]).split(
            (self.cfg.vault / self.note).read_text(encoding="utf-8")
        )
        quote = "the key idea"
        start = body.find(quote)
        result = api.add_highlight(self.cfg, self.note, quote, "", start, start + len(quote))

        before = "A new opening line.\n\n" + body
        api.write_note(self.cfg, self.note, "---\ntitle: Atlas\n---\n" + before)
        item = api.list_highlights(self.conn, self.note)[0]
        self.assertEqual(item["start_off"], before.find(quote))
        self.assertFalse(item["orphaned"])

        inside = before.replace(quote, "the really key idea")
        api.write_note(self.cfg, self.note, "---\ntitle: Atlas\n---\n" + inside)
        item = api.list_highlights(self.conn, self.note)[0]
        self.assertTrue(item["orphaned"])
        self.assertEqual(item["quote"], quote)

        after = before + "\n\nAn edit after the quote.\n"
        api.write_note(self.cfg, self.note, "---\ntitle: Atlas\n---\n" + after)
        item = api.list_highlights(self.conn, self.note)[0]
        self.assertEqual(item["start_off"], after.find(quote))

        api.remove_highlight(self.cfg, result["id"])

    def test_highlight_becomes_a_linked_note(self):
        start = (self.cfg.vault / self.note).read_text(encoding="utf-8").find(
            "the key idea"
        )
        result = api.add_highlight(
            self.cfg, self.note, "the key idea", "worth reusing", start
        )
        created = api.highlight_to_note(self.cfg, result["id"])

        text = (self.cfg.vault / created["path"]).read_text(encoding="utf-8")
        self.assertIn("the key idea", text)
        self.assertIn("worth reusing", text)
        self.assertIn("[[reading/2026-12-03-atlas]]", text)

        links = api.backlinks(self.conn, self.note)
        self.assertTrue(any(link["src"] == created["path"] for link in links))

    def test_review_intervals(self):
        start = (self.cfg.vault / self.note).read_text(encoding="utf-8").find(
            "the key idea"
        )
        result = api.add_highlight(self.cfg, self.note, "the key idea", "", start)
        api.add_review(self.cfg, result["id"])

        conn = sqlite.connect(self.cfg.db_path)
        try:
            conn.execute(
                "UPDATE reviews SET due = ? WHERE highlight_id = ?",
                (datetime.now(UTC).isoformat(timespec="seconds"), result["id"]),
            )
            conn.commit()
            due = api.due_reviews(conn)
        finally:
            conn.close()
        self.assertEqual(len(due), 1)

        remembered = api.answer_review(self.cfg, due[0]["id"], "remembered")
        self.assertEqual(remembered["interval"], 3)

        review_id = due[0]["id"]
        forgot = api.answer_review(self.cfg, review_id, "forgot")
        self.assertEqual(forgot["interval"], 1)

        later = api.answer_review(self.cfg, review_id, "later")
        self.assertEqual(later["interval"], 1)

    def test_digest_shows_a_review_once_a_day(self):
        start = (self.cfg.vault / self.note).read_text(encoding="utf-8").find(
            "the key idea"
        )
        result = api.add_highlight(self.cfg, self.note, "the key idea", "", start)
        api.add_review(self.cfg, result["id"])
        conn = sqlite.connect(self.cfg.db_path)
        try:
            conn.execute("UPDATE reviews SET due = ?", (clock.now(),))
            conn.commit()
            first = api.digest(conn, self.cfg)
            second = api.digest(conn, self.cfg)
        finally:
            conn.close()

        self.assertEqual(len(first["reviews"]), 1)
        self.assertEqual(second["reviews"], [])

    def test_export_highlight_as_a_quote(self):
        start = (self.cfg.vault / self.note).read_text(encoding="utf-8").find(
            "the key idea"
        )
        result = api.add_highlight(
            self.cfg, self.note, "the key idea", "note", start
        )
        text = api.export_highlight(self.cfg, result["id"])["text"]

        self.assertIn("> the key idea", text)
        self.assertIn("[[reading/2026-12-03-atlas]]", text)
        self.assertIn("note", text)

    def test_pdf_pages_when_pymupdf_is_available(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf is optional")
        path = self.cfg.vault / "reading" / "paper.pdf"
        document = pymupdf.open()
        page = document.new_page()
        page.insert_text((72, 72), "A PDF page about queues.")
        document.save(path)
        document.close()

        result = api.pdf_pages(self.cfg, "reading/paper.pdf")

        self.assertEqual(result["pages"][0]["page"], 1)
        self.assertIn("queues", result["pages"][0]["text"])
        api.add_highlight(
            self.cfg,
            "reading/paper.pdf",
            "queues",
            "pdf note",
            None,
            None,
            page=1,
            rects=[{"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.02}],
        )
        item = api.list_highlights(self.conn, "reading/paper.pdf")[0]
        self.assertEqual(item["page"], 1)
        self.assertEqual(item["rects"][0]["width"], 0.2)

    def test_ambiguous_quote_is_orphaned(self):
        text = "---\ntitle: Repeat\n---\nA repeated line.\n\nA repeated line.\n"
        api.write_note(self.cfg, "repeat.md", text)
        api.add_highlight(self.cfg, "repeat.md", "A repeated line.", "ambiguous")
        api.write_note(self.cfg, "repeat.md", text)

        item = api.list_highlights(self.conn, "repeat.md")[0]
        self.assertTrue(item["orphaned"])
        self.assertEqual(item["quote"], "A repeated line.")

    def test_deleted_source_keeps_an_orphaned_highlight(self):
        start = (self.cfg.vault / self.note).read_text(encoding="utf-8").find(
            "the key idea"
        )
        api.add_highlight(self.cfg, self.note, "the key idea", "keep me", start)
        api.delete_note(self.cfg, self.note)

        items = api.highlight_all(self.conn)
        self.assertTrue(any(item["orphaned"] for item in items))
        self.assertTrue(any(item["comment"] == "keep me" for item in items))

    def test_readwise_csv_import_is_deduplicated(self):
        csv_path = self.root / "readwise.csv"
        csv_path.write_text(
            "Title,Author,URL,Highlight,Note,Date\n"
            "Imported Book,Ada,https://example.com/book,"
            "A memorable line,my thought,2026-01-01\n",
            encoding="utf-8",
        )
        first = api.import_readwise(self.cfg, csv_path)
        second = api.import_readwise(self.cfg, csv_path)

        self.assertEqual(first["imported"], 1)
        self.assertEqual(second["imported"], 0)
        items = api.reading_items(self.conn, self.cfg)
        self.assertTrue(any(item["title"] == "Imported Book" for item in items))
        self.assertTrue(
            any(
                row["quote"] == "A memorable line"
                for row in api.highlight_all(self.conn)
            )
        )


if __name__ == "__main__":
    unittest.main()


class SchemaValidationTest(unittest.TestCase):
    def test_openapi_document_has_components(self):
        from engram.interfaces.web.asgi import create_app

        with tempfile.TemporaryDirectory() as tmp:
            document = create_app(config.load(home=Path(tmp))).openapi()
        self.assertEqual(document["openapi"], "3.1.0")
        self.assertIn("ReadingItem", document["components"]["schemas"])
        self.assertIn("/api/reading", document["paths"])
