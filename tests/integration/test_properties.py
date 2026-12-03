import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.store import sqlite


class PropertiesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.vault = root / "vault"
        self.vault.mkdir()

        (self.vault / "one.md").write_text(
            "---\n"
            "created: 2026-01-02\n"
            "tags: [ops]\n"
            "status: active\n"
            "priority: 3\n"
            "---\n"
            "# One\n\nFirst note body.\n",
            encoding="utf-8",
        )
        (self.vault / "two.md").write_text(
            "---\nstatus: done\n---\n# Two\n\nSecond note body.\n",
            encoding="utf-8",
        )

        self.cfg = replace(
            config.load(home=root),
            vault=self.vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_front_matter_values_are_indexed(self):
        values = api.properties_of(self.conn, self.cfg, "one.md")["values"]

        self.assertEqual(values["status"], "active")
        self.assertEqual(values["priority"], "3")
        self.assertNotIn("tags", values)
        self.assertNotIn("created", values)

    def test_schema_is_saved_and_read_back(self):
        saved = api.save_property_schema(
            self.cfg,
            [
                {
                    "name": "status",
                    "type": "select",
                    "options": ["active", "done"],
                },
                {"name": "priority", "type": "number"},
            ],
        )

        self.assertEqual(len(saved["properties"]), 2)
        names = [item["name"] for item in api.property_schema(self.cfg)]
        self.assertEqual(names, ["status", "priority"])

    def test_set_property_coerces_and_keeps_the_body(self):
        api.save_property_schema(
            self.cfg, [{"name": "priority", "type": "number"}]
        )
        api.set_property(self.cfg, "one.md", "priority", "8")

        body = (self.vault / "one.md").read_text(encoding="utf-8")
        self.assertIn("priority: 8", body)
        self.assertIn("First note body.", body)

        values = api.properties_of(self.conn, self.cfg, "one.md")["values"]
        self.assertEqual(values["priority"], "8")

    def test_select_rejects_unknown_options(self):
        api.save_property_schema(
            self.cfg,
            [
                {
                    "name": "status",
                    "type": "select",
                    "options": ["active", "done"],
                }
            ],
        )
        with self.assertRaises(EngramError):
            api.set_property(self.cfg, "one.md", "status", "paused")

    def test_note_list_filters_and_sorts_by_property(self):
        result = api.note_list(self.conn, self.cfg, {"status": "active"})

        self.assertEqual([note["path"] for note in result["notes"]], ["one.md"])

        ordered = api.note_list(self.conn, self.cfg, sort="-path")
        self.assertEqual(
            [note["path"] for note in ordered["notes"]], ["two.md", "one.md"]
        )

    def test_type_change_migrates_and_reports(self):
        api.save_property_schema(
            self.cfg, [{"name": "priority", "type": "text"}]
        )
        result = api.save_property_schema(
            self.cfg, [{"name": "priority", "type": "number"}]
        )

        self.assertEqual(result["migration"][0]["name"], "priority")
        self.assertEqual(result["migration"][0]["changed"], 1)
        self.assertIn("priority: 3", (self.vault / "one.md").read_text("utf-8"))

    def test_invalid_schema_is_rejected(self):
        with self.assertRaises(EngramError):
            api.save_property_schema(self.cfg, [{"name": "", "type": "text"}])
        with self.assertRaises(EngramError):
            api.save_property_schema(
                self.cfg, [{"name": "x", "type": "colour"}]
            )
        with self.assertRaises(EngramError):
            api.save_property_schema(
                self.cfg, [{"name": "tags", "type": "text"}]
            )


if __name__ == "__main__":
    unittest.main()
