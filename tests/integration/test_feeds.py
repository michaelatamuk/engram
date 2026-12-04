import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from engram import api, config

FEED = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Example feed</title>
<item><title>First post</title><link>https://example.com/one</link>
<description><![CDATA[<p>Hello from the feed.</p>]]></description></item>
<item><title>Second post</title><link>https://example.com/two</link>
<description>Another entry.</description></item>
</channel></rss>"""


class FeedRefreshTest(unittest.TestCase):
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

    def test_refresh_adds_unseen_entries_and_skips_seen(self):
        with patch(
            "engram.application.library.imports.feeds.url_reader.fetch_raw",
            return_value=FEED,
        ):
            first = api.refresh_feed(self.cfg, "https://example.com/feed.xml")
            second = api.refresh_feed(self.cfg, "https://example.com/feed.xml")

        self.assertEqual(first, {"feed": "Example feed", "imported": 2, "skipped": 0})
        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["skipped"], 2)
        files = sorted((self.cfg.vault / "reading").glob("*.md"))
        self.assertEqual(len(files), 2)
        text = "\n".join(path.read_text(encoding="utf-8") for path in files)
        self.assertIn("source_type: feed", text)
        self.assertIn("Hello from the feed.", text)
        self.assertIn("https://example.com/one", text)


if __name__ == "__main__":
    unittest.main()
