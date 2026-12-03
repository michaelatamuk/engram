"""The CLI is a first-class surface; exercise it in-process.

Running ``cli.main`` directly keeps the parser, every command branch and the
error handling under coverage, while still using a disposable vault.
"""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engram.interfaces import cli


class CliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        for name, text in {
            "alpha.md": "# Alpha\n\nAlpha protocol rotates keys.\n",
            "beta.md": "# Beta\n\nBeta follows Alpha.\n",
        }.items():
            (root / "vault" / "notes").mkdir(parents=True, exist_ok=True)
            (root / "vault" / "notes" / name).write_text(text, encoding="utf-8")
        self.root = root
        self.env = patch.dict(
            os.environ,
            {
                "ENGRAM_HOME": str(root),
                "ENGRAM_EMBED": "hash",
                "ENGRAM_EMBED_DIM": "64",
                "ENGRAM_LLM_BASE_URL": "http://127.0.0.1:9/v1",
                "ENGRAM_RERANK": "fake",
                "ENGRAM_TELEGRAM_TOKEN": "",
            },
        )
        self.env.start()

        self._connections: list = []
        self._connect = cli.runtime._connect

        def connect(cfg):
            conn = self._connect(cfg)
            self._connections.append(conn)
            return conn

        self.connect_patch = patch.object(cli.runtime, "_connect", connect)
        self.connect_patch.start()

        self.run_cli(["ingest"], expect=0)

    def tearDown(self):
        self.connect_patch.stop()
        for conn in self._connections:
            with contextlib.suppress(Exception):
                conn.close()
        self.env.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str], expect: int | None = 0) -> str:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(
            buffer
        ):
            code = cli.main(argv)
        if expect is not None:
            self.assertEqual(code, expect, buffer.getvalue())
        return buffer.getvalue()

    def test_find_stats_and_reset(self):
        self.assertIn("Alpha", self.run_cli(["find", "alpha"]))
        self.assertIn("matches", self.run_cli(["find", "--all", "alpha"]))
        self.run_cli(["find", "missingterm"], expect=1)
        self.assertIn("chunks", self.run_cli(["stats"]))
        self.run_cli(["reset"])
        self.run_cli(["ingest"])

    def test_add_text_file_and_url(self):
        self.run_cli(["add", "a quick capture", "--tag", "inbox"])
        path = self.root / "capture.txt"
        path.write_text("from a file", encoding="utf-8")
        self.run_cli(["add", "--file", str(path), "--title", "From file"])
        with patch(
            "engram.parse.sources.url.fetch",
            return_value=("Example", "Fetched body text."),
        ):
            self.run_cli(["add", "--url", "https://example.com/page"])
        self.run_cli(["triage"])

    def test_ask_memory_entities_links_history_related(self):
        with patch(
            "engram.interfaces.cli.commands.index.api.answer",
            return_value={"answer": "Alpha exists.", "sources": []},
        ):
            self.assertIn("Alpha exists.", self.run_cli(["ask", "what is alpha"]))
        self.run_cli(["memory", "alpha"], expect=1)
        self.run_cli(["entities", "--limit", "5"])
        self.run_cli(["links"])
        self.run_cli(["links", "--for", "notes/alpha.md"])
        self.run_cli(["links", "--broken"])
        self.run_cli(["history", "notes/alpha.md"])
        self.run_cli(["related", "notes/alpha.md"])

    def test_rm_trash_restore(self):
        self.run_cli(["rm", "notes/beta.md"])
        names = self.run_cli(["trash"]).split()
        self.assertTrue(names)
        self.run_cli(["restore", names[0]])

    def test_properties_notes_proposals_feedback(self):
        self.run_cli(["properties"])
        self.run_cli(["notes"])
        self.run_cli(["notes", "--where", "status=reading", "--sort=-path"])
        self.run_cli(["propose"])
        self.run_cli(["proposals"])
        export = self.root / "feedback.yaml"
        self.run_cli(["feedback", "--export", str(export)])
        self.assertTrue(export.is_file())
        self.run_cli(["contradictions"])

    def test_config_actions(self):
        self.assertIn("theme", self.run_cli(["config", "list"]).lower())
        self.run_cli(["config", "get", "appearance.theme"])
        self.run_cli(["config", "set", "appearance.theme", "dark"])
        export = self.root / "settings.toml"
        self.run_cli(["config", "export", "--out", str(export)])
        self.assertTrue(export.is_file())
        self.run_cli(["config", "unset", "appearance.theme"])
        simple = self.root / "simple.toml"
        simple.write_text('[appearance]\ntheme = "light"\n', encoding="utf-8")
        self.run_cli(["config", "import", str(simple)])

    def test_backup_export_and_digest(self):
        archive = self.root / "backup.zip"
        self.run_cli(["backup", str(archive)])
        self.assertTrue(archive.is_file())
        out = self.root / "note.md"
        self.run_cli(["export", "--note", "notes/alpha.md", "--out", str(out)])
        self.assertTrue(out.is_file())
        self.run_cli(["export", "--digest"])
        vault_zip = self.root / "vault.zip"
        self.run_cli(["export", "--vault", str(vault_zip)])
        self.assertTrue(vault_zip.is_file())
        self.run_cli(["export"], expect=1)
        self.run_cli(["digest", "--json"])
        self.run_cli(["digest", "--write"])

    def test_saved_and_research(self):
        self.run_cli(["saved", "--add", "keys", "--query", "alpha"])
        self.run_cli(["saved"])
        self.run_cli(["research"])
        self.run_cli(["saved", "--remove", "keys"])

    def test_import_readwise_and_audio(self):
        folder = self.root / "importme"
        folder.mkdir()
        (folder / "one.md").write_text("# Imported\n\nBody.\n", encoding="utf-8")
        self.run_cli(["import", str(folder)])
        self.run_cli(["import", str(self.root / "missing")], expect=1)

        with patch(
            "engram.interfaces.cli.commands.reading.api.import_readwise",
            return_value={"imported": 1, "skipped": 0, "rows": 1},
        ):
            self.run_cli(["readwise", str(folder / "one.md")])

        with patch(
            "engram.interfaces.cli.commands.reading.api.import_audio",
            return_value={"duplicate": False, "path": "inbox/audio.md"},
        ):
            self.run_cli(["audio", str(folder / "one.md")])

    def test_watch_telegram_serve_mcp_and_doctor(self):
        with patch("engram.interfaces.watcher.run", return_value=0) as watch:
            self.run_cli(["watch", "--once"])
            watch.assert_called_once()
        with patch("engram.interfaces.telegram.run", return_value=0) as bot:
            self.run_cli(["telegram", "--token", "x", "--once"])
            bot.assert_called_once()
        with patch("engram.interfaces.web.asgi.serve") as server:
            self.run_cli(["serve", "--port", "0"])
            server.assert_called_once()
        with patch("engram.interfaces.mcp.server.serve") as mcp:
            self.run_cli(["mcp"])
            mcp.assert_called_once()
        self.run_cli(["doctor"], expect=None)

    def test_table_and_eval_error_paths(self):
        with patch(
            "engram.interfaces.cli.commands.integrations.api.extract_table",
            return_value={
                "columns": ["name"],
                "rows": [{"path": "notes/alpha.md", "values": {"name": "Alpha"}}],
            },
        ):
            self.assertIn(
                "Alpha",
                self.run_cli(["table", "alpha", "--columns", "name"]),
            )
        self.run_cli(["eval", "--questions", str(self.root / "missing.yaml")], expect=1)


if __name__ == "__main__":
    unittest.main()
