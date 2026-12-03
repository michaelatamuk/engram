import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engram import config
from engram import settings_registry as registry


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_defaults_come_from_one_registry(self):
        cfg = config.load(home=self.home)

        self.assertEqual(cfg.results_per_page, 5)
        self.assertEqual(cfg.answer_length, "medium")
        self.assertEqual(cfg.theme, "system")
        self.assertEqual(cfg.vault, (self.home / "vault").resolve())

    def test_file_beats_defaults(self):
        registry.write(self.home, {"search.results_per_page": 12})
        cfg = config.load(home=self.home)

        self.assertEqual(cfg.results_per_page, 12)
        self.assertIn("[search]", registry.settings_file(self.home).read_text())

    def test_environment_beats_the_file(self):
        registry.write(self.home, {"search.results_per_page": 12})
        with patch.dict(os.environ, {"ENGRAM_RESULTS": "9"}):
            cfg = config.load(home=self.home)

        self.assertEqual(cfg.results_per_page, 9)

    def test_human_validation_messages(self):
        with self.assertRaises(registry.SettingError) as caught:
            registry.write(self.home, {"search.results_per_page": 500})
        self.assertEqual(
            str(caught.exception),
            "Results per page must be at most 50.",
        )

        with self.assertRaises(registry.SettingError) as caught:
            registry.write(self.home, {"search.results_per_page": "many"})
        self.assertIn("whole number", str(caught.exception))

        with self.assertRaises(registry.SettingError) as caught:
            registry.write(self.home, {"answers.length": "epic"})
        self.assertIn("must be one of", str(caught.exception))

    def test_environment_locked_values_refuse_writes(self):
        with patch.dict(os.environ, {"ENGRAM_RESULTS": "9"}), self.assertRaises(
            registry.SettingError
        ) as caught:
            registry.write(self.home, {"search.results_per_page": 12})

        self.assertIn("fixed by the environment", str(caught.exception))

    def test_secrets_are_masked_unless_revealed(self):
        registry.write(self.home, {"answers.api_key": "sk-secret"})
        masked = {
            item["key"]: item
            for item in registry.describe(self.home, reveal=False)
        }
        revealed = {
            item["key"]: item
            for item in registry.describe(self.home, reveal=True)
        }

        self.assertEqual(masked["answers.api_key"]["value"], "set")
        self.assertEqual(revealed["answers.api_key"]["value"], "sk-secret")

    def test_export_and_import_round_trip_without_secrets(self):
        registry.write(
            self.home,
            {"search.results_per_page": 12, "answers.api_key": "sk-secret"},
        )
        text = registry.dump(
            self.home,
            {
                key: value
                for key, value in registry.file_values(self.home).items()
                if key not in registry.SECRET_KEYS
            },
        )
        self.assertNotIn("sk-secret", text)

        parsed = registry.parse_document(
            'schema_version = 1\n[search]\nresults_per_page = 7\n'
        )
        self.assertEqual(parsed["search.results_per_page"], 7)

    def test_backup_keeps_the_previous_file(self):
        registry.write(self.home, {"search.results_per_page": 12})
        saved = registry.backup(self.home)

        self.assertIsNotNone(saved)
        self.assertTrue(saved and saved.is_file())

    def test_unknown_keys_are_rejected(self):
        with self.assertRaises(registry.SettingError):
            registry.write(self.home, {"nope.value": 1})
        with self.assertRaises(registry.SettingError):
            registry.parse_document('[search]\nnot_a_setting = 1\n')

    def test_primary_copy_avoids_banned_terms(self):
        banned = {"embedding", "bm25", "chunk", "rerank", "vector"}
        for setting in registry.SETTINGS:
            copy = f"{setting.label} {setting.help}".lower()
            for term in banned:
                self.assertNotIn(
                    term,
                    copy,
                    f"{setting.key} uses '{term}' in primary copy",
                )

    def test_settings_file_is_private_when_it_holds_a_secret(self):
        registry.write(self.home, {"answers.api_key": "sk-secret"})
        path = registry.settings_file(self.home)

        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
