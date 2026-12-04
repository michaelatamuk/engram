import base64
import sqlite3
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path

from engram import api, config


class SourceImportTest(unittest.TestCase):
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

    def _files(self, folder: str) -> list[Path]:
        return sorted((self.cfg.vault / folder).glob("*.md"))

    def _epub(self) -> Path:
        path = Path(self._tmp.name) / "book.epub"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("mimetype", "application/epub+zip")
            archive.writestr(
                "META-INF/container.xml",
                """<?xml version="1.0"?>
                <container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"
                           version="1.0">
                  <rootfiles>
                    <rootfile full-path="OEBPS/content.opf"
                              media-type="application/oebps-package+xml"/>
                  </rootfiles>
                </container>""",
            )
            archive.writestr(
                "OEBPS/content.opf",
                """<?xml version="1.0"?>
                <package xmlns="http://www.idpf.org/2007/opf" version="3.0">
                  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
                    <dc:title>Test Book</dc:title>
                    <dc:creator>Ada Lovelace</dc:creator>
                  </metadata>
                  <manifest>
                    <item id="c1" href="chapter1.xhtml"
                          media-type="application/xhtml+xml"/>
                  </manifest>
                  <spine><itemref idref="c1"/></spine>
                </package>""",
            )
            archive.writestr(
                "OEBPS/chapter1.xhtml",
                """<html><body><h1>Chapter One</h1>
                <p>Hello <b>world</b>.</p></body></html>""",
            )
        return path

    def test_epub_becomes_a_library_note(self):
        result = api.import_source(self.cfg, "epub", self._epub())

        self.assertEqual(result["imported"], 1)
        files = self._files("reading")
        self.assertEqual(len(files), 1)
        text = files[0].read_text(encoding="utf-8")
        self.assertIn("title: Test Book", text)
        self.assertIn("source_type: epub", text)
        self.assertIn("## Chapter One", text)
        self.assertIn("Hello world.", text)

    def test_vtt_transcript_keeps_timestamps(self):
        path = Path(self._tmp.name) / "talk.vtt"
        path.write_text(
            "WEBVTT\n\n00:01.000 --> 00:03.000\nHello there.\n\n"
            "00:03.000 --> 00:05.000\nSecond cue.\n",
            encoding="utf-8",
        )

        result = api.import_source(self.cfg, "transcript", path)

        self.assertEqual(result["cues"], 2)
        text = self._files("reading")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: transcript", text)
        self.assertIn("**[00:01]** Hello there.", text)

    def test_csv_becomes_a_markdown_table(self):
        path = Path(self._tmp.name) / "table.csv"
        path.write_text("name,status\natlas,active\nslow,reading\n", encoding="utf-8")

        result = api.import_source(self.cfg, "csv", path)

        self.assertEqual(result["rows"], 2)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("| name | status |", text)
        self.assertIn("| atlas | active |", text)

    def test_code_becomes_a_fenced_note(self):
        path = Path(self._tmp.name) / "layout.py"
        path.write_text("print('hello')\n", encoding="utf-8")

        api.import_source(self.cfg, "code", path)

        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: code", text)
        self.assertIn("```py", text)

    def test_bookmarks_and_feeds_become_link_notes(self):
        bookmarks = Path(self._tmp.name) / "bookmarks.html"
        bookmarks.write_text(
            '<a href="https://example.com/one">One</a>'
            '<a href="https://example.com/two">Two</a>',
            encoding="utf-8",
        )
        feeds = Path(self._tmp.name) / "feeds.opml"
        feeds.write_text(
            '<opml><body><outline text="Example" xmlUrl="https://example.com/rss"/></body></opml>',
            encoding="utf-8",
        )

        api.import_source(self.cfg, "bookmarks", bookmarks)
        api.import_source(self.cfg, "feeds", feeds)

        files = self._files("imported")
        self.assertEqual(len(files), 2)
        joined = "\n".join(path.read_text(encoding="utf-8") for path in files)
        self.assertIn("source_type: bookmarks", joined)
        self.assertIn("source_type: feeds", joined)
        self.assertIn("https://example.com/rss", joined)

    def test_slack_chat_json_keeps_messages(self):
        path = Path(self._tmp.name) / "slack.json"
        path.write_text(
            '[{"user":"ada","text":"Ship the index."},'
            '{"user":"grace","text":"Agreed."}]',
            encoding="utf-8",
        )

        result = api.import_source(self.cfg, "chat", path)

        self.assertEqual(result["messages"], 2)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("**ada**", text)
        self.assertIn("Ship the index.", text)

    def test_image_becomes_a_note_with_an_attachment(self):
        path = Path(self._tmp.name) / "whiteboard.png"
        path.write_bytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
            )
        )

        result = api.import_source(self.cfg, "image", path)

        self.assertEqual(result["attachments"], 1)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: image", text)
        self.assertIn("![whiteboard](", text)
        self.assertEqual(len(list((self.cfg.vault / "attachments").iterdir())), 1)

    def test_eml_becomes_an_email_note(self):
        path = Path(self._tmp.name) / "message.eml"
        path.write_text(
            "From: Ada <ada@example.com>\n"
            "To: Grace <grace@example.com>\n"
            "Subject: Index decision\n"
            "Date: Fri, 4 Dec 2026 10:00:00 +0000\n"
            "Content-Type: text/plain; charset=utf-8\n\n"
            "Keep the index disposable.\n",
            encoding="utf-8",
        )

        api.import_source(self.cfg, "email", path)

        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: email", text)
        self.assertIn("**From:** Ada <ada@example.com>", text)
        self.assertIn("Keep the index disposable.", text)

    def test_rss_feed_becomes_a_digest_note(self):
        path = Path(self._tmp.name) / "feed.xml"
        path.write_text(
            '<rss version="2.0"><channel><title>Example feed</title>'
            "<item><title>First post</title>"
            "<link>https://example.com/post</link>"
            "<description><![CDATA[<p>Hello from the feed.</p>]]></description>"
            "</item></channel></rss>",
            encoding="utf-8",
        )

        result = api.import_source(self.cfg, "rss", path)

        self.assertEqual(result["items"], 1)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: feed", text)
        self.assertIn("## First post", text)
        self.assertIn("Hello from the feed.", text)

    def test_mbox_thread_keeps_messages(self):
        path = Path(self._tmp.name) / "thread.mbox"
        path.write_text(
            "From ada@example.com Sat Dec  4 10:00:00 2026\n"
            "From: Ada <ada@example.com>\n"
            "Subject: Index decision\n"
            "Date: Fri, 4 Dec 2026 10:00:00 +0000\n"
            "Content-Type: text/plain; charset=utf-8\n\n"
            "Keep the index disposable.\n\n"
            "From grace@example.com Sat Dec  4 10:05:00 2026\n"
            "From: Grace <grace@example.com>\n"
            "Subject: Index decision\n"
            "Date: Fri, 4 Dec 2026 10:05:00 +0000\n"
            "Content-Type: text/plain; charset=utf-8\n\n"
            "Agreed.\n",
            encoding="utf-8",
        )

        result = api.import_source(self.cfg, "mbox", path)

        self.assertEqual(result["messages"], 2)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: email_thread", text)
        self.assertIn("Keep the index disposable.", text)
        self.assertIn("Agreed.", text)

    def test_browser_history_becomes_a_visited_pages_note(self):
        path = Path(self._tmp.name) / "History.sqlite"
        connection = sqlite3.connect(path)
        connection.execute(
            "CREATE TABLE urls (url TEXT, title TEXT, visit_count INTEGER)"
        )
        connection.execute(
            "INSERT INTO urls VALUES (?, ?, ?)",
            ("https://example.com/atlas", "Atlas", 7),
        )
        connection.commit()
        connection.close()

        result = api.import_source(self.cfg, "history", path)

        self.assertEqual(result["urls"], 1)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("source_type: history", text)
        self.assertIn("[Atlas](https://example.com/atlas) · 7", text)

    def test_chat_export_keeps_speakers(self):
        path = Path(self._tmp.name) / "chat.txt"
        path.write_text(
            "12/04/2026, 10:30 - Ada: We should ship the index.\n"
            "12/04/2026, 10:31 - Grace: Agreed.\n",
            encoding="utf-8",
        )

        result = api.import_source(self.cfg, "chat", path)

        self.assertEqual(result["messages"], 2)
        text = self._files("imported")[0].read_text(encoding="utf-8")
        self.assertIn("**Ada**", text)
        self.assertIn("We should ship the index.", text)


if __name__ == "__main__":
    unittest.main()
