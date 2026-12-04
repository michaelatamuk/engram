import shutil
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engram.store import sqlite
from engram.store.sqlite import catalog as catalog_store
from engram.store.sqlite import meta as meta_store
from engram.store.sqlite import migrations as migration_store

STORE = Path(sqlite.__file__).resolve().parents[1]
SCHEMA = STORE / "schema.sql"
MIGRATIONS = STORE / "migrations"


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.conn = sqlite.connect(self.root / "index.db")
        self.latest = migration_store.latest_version()

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def _old_database(self, version: int) -> sqlite3.Connection:
        """A database as it looked after ``version``, before newer migrations."""
        migrations = self.root / f"migrations-{version}"
        migrations.mkdir()
        for path in sorted(MIGRATIONS.glob("[0-9]*.sql")):
            if int(path.name.split("_", 1)[0]) <= version:
                shutil.copyfile(path, migrations / path.name)

        conn = sqlite3.connect(self.root / f"old-{version}.db")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        migration_store.apply_migrations(conn, migrations)
        return conn

    def test_fresh_database_is_at_the_latest_version(self):
        self.assertEqual(
            meta_store.meta_get(self.conn, "schema_version"), str(self.latest)
        )

    def test_a_new_migration_runs_exactly_once(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        version = self.latest + 1
        (migrations / f"{version:04d}_extra.sql").write_text(
            "CREATE TABLE extra (id INTEGER PRIMARY KEY, note TEXT);",
            encoding="utf-8",
        )

        self.assertEqual(migration_store.apply_migrations(self.conn, migrations), [version])
        self.assertEqual(
            meta_store.meta_get(self.conn, "schema_version"), str(version)
        )
        exists = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='extra'"
        ).fetchone()
        self.assertIsNotNone(exists)

        # Second run applies nothing.
        self.assertEqual(migration_store.apply_migrations(self.conn, migrations), [])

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

        self.assertEqual(migration_store.apply_migrations(self.conn, migrations), [first, second])

    def test_reset_keeps_the_schema_version(self):
        catalog_store.save_file(self.conn, "note.md", 1.0, "sha")

        meta_store.reset(self.conn)

        self.assertEqual(
            meta_store.meta_get(self.conn, "schema_version"), str(self.latest)
        )
        self.assertEqual(meta_store.counts(self.conn)["files"], 0)

    def test_concurrent_first_connections_do_not_race(self):
        fresh = self.root / "concurrent.db"

        def open_once(_):
            conn = sqlite.connect(fresh)
            try:
                return meta_store.meta_get(conn, "schema_version")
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
        conn = self._old_database(self.latest - 1)
        try:
            conn.execute("DROP TABLE schema_migrations")
            meta_store.meta_set(conn, "schema_version", str(self.latest - 1))
            conn.commit()

            applied = migration_store.apply_migrations(conn)

            self.assertEqual(applied, [self.latest])
            rows = conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
            self.assertEqual(
                [row["version"] for row in rows], list(range(1, self.latest + 1))
            )
            self.assertEqual(
                meta_store.meta_get(conn, "schema_version"), str(self.latest)
            )
        finally:
            conn.close()

    def test_migration_renames_annotation_rows_in_place(self):
        conn = self._old_database(17)
        try:
            conn.execute(
                "INSERT INTO files(id, path, mtime, sha) "
                "VALUES (1, 'note.md', 1.0, 'sha')"
            )
            conn.execute(
                "INSERT INTO annotations"
                "(id, path, quote, comment, created, color, orphaned) "
                "VALUES (7, 'note.md', 'Kept quote', 'Kept comment', "
                "'2026-01-01T00:00:00+00:00', 'amber', 0)"
            )
            conn.execute(
                "INSERT INTO chunks(file_id, ord, heading, text, annotation_id) "
                "VALUES (1, 0, '', 'highlight chunk', 7)"
            )
            conn.execute(
                "INSERT INTO reviews(annotation_id, due, interval, created) "
                "VALUES (7, '2026-01-02T00:00:00+00:00', 1, "
                "'2026-01-01T00:00:00+00:00')"
            )
            conn.commit()

            applied = migration_store.apply_migrations(conn)

            self.assertEqual(applied, list(range(18, self.latest + 1)))
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            self.assertIn("highlights", tables)
            self.assertNotIn("annotations", tables)

            row = conn.execute(
                "SELECT id, path, quote, comment FROM highlights WHERE id = 7"
            ).fetchone()
            self.assertEqual(
                dict(row),
                {
                    "id": 7,
                    "path": "note.md",
                    "quote": "Kept quote",
                    "comment": "Kept comment",
                },
            )
            review = conn.execute(
                "SELECT highlight_id FROM reviews WHERE highlight_id = 7"
            ).fetchone()
            self.assertEqual(review["highlight_id"], 7)
            chunk = conn.execute(
                "SELECT highlight_id FROM chunks WHERE highlight_id = 7"
            ).fetchone()
            self.assertEqual(chunk["highlight_id"], 7)

            review_columns = {
                column["name"]
                for column in conn.execute("PRAGMA table_info(reviews)")
            }
            chunk_columns = {
                column["name"]
                for column in conn.execute("PRAGMA table_info(chunks)")
            }
            self.assertIn("highlight_id", review_columns)
            self.assertNotIn("annotation_id", review_columns)
            self.assertIn("highlight_id", chunk_columns)
            self.assertNotIn("annotation_id", chunk_columns)
        finally:
            conn.close()

    def test_changed_migration_is_refused(self):
        migrations = self.root / "migrations"
        migrations.mkdir()
        version = self.latest + 1
        path = migrations / f"{version:04d}_once.sql"
        path.write_text("CREATE TABLE once (id INTEGER);", encoding="utf-8")
        self.assertEqual(migration_store.apply_migrations(self.conn, migrations), [version])

        path.write_text(
            "CREATE TABLE once (id INTEGER, extra TEXT);", encoding="utf-8"
        )
        with self.assertRaises(migration_store.MigrationError):
            migration_store.apply_migrations(self.conn, migrations)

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

        with self.assertRaises(migration_store.MigrationError):
            migration_store.apply_migrations(self.conn, migrations)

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
            migration_store.apply_migrations(self.conn, migrations)

        partial = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='partial'"
        ).fetchone()
        recorded = self.conn.execute(
            "SELECT version FROM schema_migrations WHERE version = ?", (version,)
        ).fetchone()
        self.assertIsNone(partial)
        self.assertIsNone(recorded)
        self.assertEqual(
            meta_store.meta_get(self.conn, "schema_version"), str(self.latest)
        )


if __name__ == "__main__":
    unittest.main()
