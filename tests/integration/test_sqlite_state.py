import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.store import sqlite
from engram.store.sqlite import catalog as catalog_store
from engram.store.sqlite import jobs as job_store
from engram.store.sqlite import memory as memory_store
from engram.store.sqlite import meta as meta_store


class ConcurrentWriteTest(unittest.TestCase):
    def setUp(self):
        # A background reindex can keep the SQLite handle briefly on Windows;
        # a leaked temp folder is better than a false CI failure.
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self._tmp.name) / "index.db"
        sqlite.connect(self.db).close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_concurrent_writers_do_not_collide(self):
        def write(index: int) -> int:
            conn = sqlite.connect(self.db)
            try:
                catalog_store.save_file(conn, f"note-{index}.md", 1.0, f"sha-{index}")
                memory_store.add_event(conn, "2026-01-01T00:00:00+00:00", "test", str(index))
                conn.commit()
                return index
            finally:
                conn.close()

        with ThreadPoolExecutor(max_workers=8) as pool:
            done = list(pool.map(write, range(40)))

        self.assertEqual(done, list(range(40)))
        conn = sqlite.connect(self.db)
        try:
            self.assertEqual(meta_store.counts(conn)["files"], 40)
            events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            self.assertEqual(events, 40)
        finally:
            conn.close()

    def test_job_survives_a_new_connection(self):
        conn = sqlite.connect(self.db)
        try:
            job_store.create_job(conn, "job-persist", "reindex", "2026-01-01T00:00:00+00:00")
            conn.commit()
        finally:
            conn.close()

        fresh = sqlite.connect(self.db)
        try:
            found = job_store.get_job(fresh, "job-persist")
        finally:
            fresh.close()

        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found["status"], "running")
        self.assertEqual(found["kind"], "reindex")

    def test_reads_do_not_wait_for_an_open_writer(self):
        writer = sqlite.connect(self.db)
        writer.execute(
            "INSERT INTO events(ts, kind, ref) VALUES ('2026-01-01', 'test', '1')"
        )
        self.assertTrue(writer.in_transaction)
        try:
            def read_count() -> int:
                reader = sqlite.connect(self.db)
                try:
                    return reader.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                finally:
                    reader.close()

            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(read_count)
                self.assertEqual(future.result(timeout=5), 0)
        finally:
            writer.rollback()
            writer.close()

    def test_only_the_newest_undo_batches_are_kept(self):
        conn = sqlite.connect(self.db)
        try:
            for index in range(15):
                job_store.add_undo_batch(
                    conn,
                    f"token-{index}",
                    [{"path": "a.md", "content": f"content-{index}"}],
                    "2026-01-01T00:00:00+00:00",
                )
            conn.commit()
            kept = conn.execute("SELECT COUNT(*) FROM undo_batches").fetchone()[0]
            items = conn.execute("SELECT COUNT(*) FROM undo_items").fetchone()[0]
        finally:
            conn.close()

        self.assertEqual(kept, job_store.UNDO_BATCHES_KEEP)
        self.assertEqual(items, job_store.UNDO_BATCHES_KEEP)


class DurableApiStateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(self._tmp.name)
        self.vault = root / "vault"
        self.vault.mkdir()
        (self.vault / "a.md").write_text(
            "# A\n\nSee [[target]] for details.", encoding="utf-8"
        )
        (self.vault / "target.md").write_text("# Target\n\nbody", encoding="utf-8")
        self.cfg = replace(
            config.load(home=root),
            vault=self.vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
            memory=True,
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            api.ingest(conn, self.cfg)
        finally:
            conn.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_reindex_job_is_visible_from_a_fresh_connection(self):
        started = api.start_reindex(self.cfg)
        self.assertEqual(started["status"], "running")

        # api.job opens its own connection; nothing lives in module state.
        found = api.job(self.cfg, started["id"])
        self.assertIsNotNone(found)

        for _ in range(100):
            current = api.job(self.cfg, started["id"])
            if current is not None and current["status"] != "running":
                break
            time.sleep(0.05)

        self.assertIsNotNone(current)
        assert current is not None
        self.assertEqual(current["status"], "done")
        self.assertIsNotNone(current["counters"])

    def test_undo_survives_a_process_like_restart(self):
        before = (self.vault / "a.md").read_text(encoding="utf-8")
        result = api.bulk_notes(self.cfg, "tag", ["a.md"], "ops")
        self.assertIn("ops", (self.vault / "a.md").read_text(encoding="utf-8"))

        # Drop every open handle and rebuild settings, as a new process would.
        sqlite.connect(self.cfg.db_path).close()
        restarted = replace(self.cfg)

        api.undo_bulk(restarted, result["undo"])
        self.assertEqual((self.vault / "a.md").read_text(encoding="utf-8"), before)

        with self.assertRaises(EngramError):
            api.undo_bulk(restarted, result["undo"])


if __name__ == "__main__":
    unittest.main()
