import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engram.store import sqlite


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.conn = sqlite.connect(self.root / "index.db")
        self.latest = sqlite.latest_version()

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_fresh_database_is_at_the_latest_version(self):
        self.assertEqual(
            sqlite.meta_get(self.conn, "schema_version"), str(self.latest)
        )

    def test_a_new_migration_runs_exactly_once(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        version = self.latest + 1
        (migrations / f"{version:04d}_extra.sql").write_text(
            "CREATE TABLE extra (id INTEGER PRIMARY KEY, note TEXT);",
            encoding="utf-8",
        )

        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [version])
        self.assertEqual(
            sqlite.meta_get(self.conn, "schema_version"), str(version)
        )
        exists = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='extra'"
        ).fetchone()
        self.assertIsNotNone(exists)

        # Second run applies nothing.
        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [])

    def test_migrations_apply_in_numeric_order(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        first, second = self.latest + 1, self.latest + 2
        (migrations / f"{second:04d}_later.sql").write_text(
            "CREATE TABLE later (id INTEGER);", "utf-8"
        )
        (migrations / f"{first:04d}_earlier.sql").write_text(
            "CREATE TABLE earlier (id INTEGER);", "utf-8"
        )

        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [first, second])

    def test_reset_keeps_the_schema_version(self):
        sqlite.save_file(self.conn, "note.md", 1.0, "sha")

        sqlite.reset(self.conn)

        self.assertEqual(
            sqlite.meta_get(self.conn, "schema_version"), str(self.latest)
        )
        self.assertEqual(sqlite.counts(self.conn)["files"], 0)

    def test_concurrent_first_connections_do_not_race(self):
        fresh = self.root / "concurrent.db"

        def open_once(_):
            conn = sqlite.connect(fresh)
            try:
                return sqlite.meta_get(conn, "schema_version")
            finally:
                conn.close()

        with ThreadPoolExecutor(8) as pool:
            versions = list(pool.map(open_once, range(8)))

        self.assertEqual(set(versions), {str(self.latest)})


if __name__ == "__main__":
    unittest.main()
