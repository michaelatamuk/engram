import tempfile
import unittest
from pathlib import Path

from engram.store import sqlite


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.conn = sqlite.connect(self.root / "index.db")

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_fresh_database_is_at_baseline(self):
        self.assertEqual(sqlite.meta_get(self.conn, "schema_version"), "1")

    def test_a_new_migration_runs_exactly_once(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        (migrations / "0002_extra.sql").write_text(
            "CREATE TABLE extra (id INTEGER PRIMARY KEY, note TEXT);",
            encoding="utf-8",
        )

        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [2])
        self.assertEqual(sqlite.meta_get(self.conn, "schema_version"), "2")
        exists = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='extra'"
        ).fetchone()
        self.assertIsNotNone(exists)

        # Second run applies nothing.
        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [])

    def test_migrations_apply_in_numeric_order(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        (migrations / "0003_third.sql").write_text("CREATE TABLE third (id INTEGER);", "utf-8")
        (migrations / "0002_second.sql").write_text("CREATE TABLE second (id INTEGER);", "utf-8")

        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [2, 3])

    def test_reset_keeps_the_schema_version(self):
        sqlite.save_file(self.conn, "note.md", 1.0, "sha")

        sqlite.reset(self.conn)

        self.assertEqual(sqlite.meta_get(self.conn, "schema_version"), "1")
        self.assertEqual(sqlite.counts(self.conn)["files"], 0)


if __name__ == "__main__":
    unittest.main()
