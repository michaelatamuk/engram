import tempfile
import unittest
import urllib.error
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, patch

from engram import api, config
from engram.config import registry
from engram.store import sqlite

UPDATE_URLOPEN = "engram.application.operations.settings.connection.urllib.request.urlopen"


class SettingsApiTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=self.home),
            vault=self.home / "vault",
            db_path=self.home / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
        )
        self.cfg.vault.mkdir(parents=True)
        (self.cfg.vault / "note.md").write_text(
            "# Note\n\nA short note about budgets.", encoding="utf-8"
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            api.ingest(conn, self.cfg)
        finally:
            conn.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_describe_hides_secrets(self):
        api.update_settings(self.cfg, {"answers.api_key": "sk-live"})
        items = {
            item["key"]: item
            for item in api.settings_described(self.cfg)["settings"]
        }

        self.assertEqual(items["answers.api_key"]["value"], "set")
        self.assertTrue(items["answers.api_key"]["is_set"])
        self.assertNotIn("sk-live", str(items))

    def test_notification_settings_are_wired(self):
        api.update_settings(
            self.cfg,
            {
                "notifications.daily": True,
                "notifications.time": "07:30",
                "notifications.chat": "@engram",
            },
        )
        loaded = config.load(home=self.home)

        self.assertTrue(loaded.notify_daily)
        self.assertEqual(loaded.notify_time, "07:30")
        self.assertEqual(loaded.telegram_chat, "@engram")
        items = {
            item["key"]: item
            for item in api.settings_described(self.cfg)["settings"]
        }
        self.assertEqual(items["notifications.daily"]["group"], "Reminders")

    def test_change_is_written_and_logged(self):
        result = api.update_settings(
            self.cfg, {"search.results_per_page": 11}, surface="test"
        )

        self.assertEqual(result["changes"]["search.results_per_page"]["to"], 11)
        self.assertEqual(
            config.load(home=self.home).results_per_page, 11
        )

        conn = sqlite.connect(self.cfg.db_path)
        try:
            row = conn.execute(
                "SELECT kind, ref, payload FROM events "
                "WHERE kind = 'settings.changed' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()

        self.assertEqual(row["ref"], "search.results_per_page")
        self.assertIn('"surface": "test"', row["payload"])

    def test_reset_returns_to_the_default(self):
        api.update_settings(self.cfg, {"search.results_per_page": 11})
        api.reset_setting(self.cfg, "search.results_per_page")

        self.assertEqual(config.load(home=self.home).results_per_page, 5)

    def test_export_leaves_secrets_out_and_import_applies(self):
        api.update_settings(self.cfg, {"answers.api_key": "sk-live"})
        exported = api.export_settings(self.cfg)["text"]

        self.assertNotIn("sk-live", exported)
        self.assertIn("results_per_page", exported)

        api.import_settings(
            self.cfg,
            'schema_version = 1\n[search]\nresults_per_page = 9\n[answers]\nlength = "short"\n',
        )
        fresh = config.load(home=self.home)
        self.assertEqual(fresh.results_per_page, 9)
        self.assertEqual(fresh.answer_length, "short")
        self.assertTrue(
            registry.settings_file(self.home).with_suffix(".toml.bak").is_file()
        )

    def test_export_can_be_imported_back(self):
        text = api.export_settings(self.cfg)["text"]

        api.import_settings(self.cfg, text)

        self.assertEqual(config.load(home=self.home).results_per_page, 5)
        self.assertIsNone(config.load(home=self.home).min_score)

    def test_reset_all_backs_up_the_previous_file(self):
        api.update_settings(self.cfg, {"search.results_per_page": 11})
        result = api.reset_all_settings(self.cfg, surface="test")

        self.assertTrue(result["reset"])
        self.assertIsNotNone(result["backup"])
        self.assertFalse(registry.settings_file(self.home).exists())
        self.assertEqual(config.load(home=self.home).results_per_page, 5)

    def test_impact_counts_passages(self):
        items = api.settings_impact(self.cfg, ["meaning.model"])

        self.assertEqual(len(items), 1)
        self.assertIn("passage", items[0]["message"])
        self.assertIn("second", items[0]["message"])

    def test_health_explains_itself(self):
        conn = sqlite.connect(self.cfg.db_path)
        try:
            result = api.health(conn, self.cfg)
        finally:
            conn.close()

        self.assertEqual(result["files"], 1)
        self.assertIn("1 passages", result["sentence"])
        self.assertIn("local", result["sentence"])

    def test_connection_reports_success(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        response.__exit__.return_value = False

        with patch(UPDATE_URLOPEN, return_value=response):
            result = api.test_connection(self.cfg, "answers")

        self.assertTrue(result["ok"])
        self.assertIn("answered", result["message"])

    def test_connection_reports_a_refused_key(self):
        error = urllib.error.HTTPError(
            "http://x/models", 401, "unauthorized", {}, None
        )
        with patch(UPDATE_URLOPEN, side_effect=error):
            result = api.test_connection(self.cfg, "answers")

        self.assertFalse(result["ok"])
        self.assertIn("key", result["message"])

    def test_connection_reports_an_unreachable_service(self):
        with patch(
            UPDATE_URLOPEN,
            side_effect=OSError("connection refused"),
        ):
            result = api.test_connection(self.cfg, "meaning")

        self.assertFalse(result["ok"])
        self.assertIn("Could not reach", result["message"])

    def test_unknown_setting_is_a_clean_error(self):
        with self.assertRaises(RuntimeError):
            api.update_settings(self.cfg, {"nope.value": 1})


if __name__ == "__main__":
    unittest.main()
