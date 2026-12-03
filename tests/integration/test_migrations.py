import sqlite3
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

    def test_registry_records_every_applied_version(self):
        rows = self.conn.execute(
            "SELECT version, checksum, applied_at FROM schema_migrations "
            "ORDER BY version"
        ).fetchall()

        self.assertEqual([row["version"] for row in rows], list(range(1, self.latest + 1)))
        self.assertTrue(all(row["checksum"] for row in rows))
        self.assertTrue(all(row["applied_at"] for row in rows))

    def test_legacy_database_without_a_registry_is_backfilled(self):
        legacy = self.root / "legacy.db"
        conn = sqlite.connect(legacy)
        try:
            conn.execute("DROP TABLE schema_migrations")
            sqlite.meta_set(conn, "schema_version", str(self.latest - 1))
            conn.commit()

            applied = sqlite.apply_migrations(conn)

            self.assertEqual(applied, [self.latest])
            rows = conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
            self.assertEqual(
                [row["version"] for row in rows], list(range(1, self.latest + 1))
            )
            self.assertEqual(
                sqlite.meta_get(conn, "schema_version"), str(self.latest)
            )
        finally:
            conn.close()

    def test_changed_migration_is_refused(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        version = self.latest + 1
        path = migrations / f"{version:04d}_once.sql"
        path.write_text("CREATE TABLE once (id INTEGER);", encoding="utf-8")
        self.assertEqual(sqlite.apply_migrations(self.conn, migrations), [version])

        path.write_text(
            "CREATE TABLE once (id INTEGER, extra TEXT);", encoding="utf-8"
        )
        with self.assertRaises(sqlite.MigrationError):
            sqlite.apply_migrations(self.conn, migrations)

    def test_duplicate_migration_versions_are_refused(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        version = self.latest + 1
        (migrations / f"{version:04d}_first.sql").write_text(
            "CREATE TABLE first (id INTEGER);", encoding="utf-8"
        )
        (migrations / f"{version:04d}_second.sql").write_text(
            "CREATE TABLE second (id INTEGER);", encoding="utf-8"
        )

        with self.assertRaises(sqlite.MigrationError):
            sqlite.apply_migrations(self.conn, migrations)

    def test_failed_migration_rolls_back_and_is_not_recorded(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        version = self.latest + 1
        (migrations / f"{version:04d}_broken.sql").write_text(
            "CREATE TABLE partial (id INTEGER);\n"
            "INSERT INTO missing_table VALUES (1);",
            encoding="utf-8",
        )

        with self.assertRaises(sqlite3.OperationalError):
            sqlite.apply_migrations(self.conn, migrations)

        partial = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='partial'"
        ).fetchone()
        recorded = self.conn.execute(
            "SELECT version FROM schema_migrations WHERE version = ?", (version,)
        ).fetchone()
        self.assertIsNone(partial)
        self.assertIsNone(recorded)
        self.assertEqual(
            sqlite.meta_get(self.conn, "schema_version"), str(self.latest)
        )


if __name__ == "__main__":
    unittest.main()
