"""Background reindex jobs and their status records."""

from __future__ import annotations

import threading
import uuid

from ...config import Settings
from ...log import get
from ...store import sqlite
from ...store.sqlite import jobs as job_store
from ..clock import now
from ..content.indexing.ingest import ingest

log = get("application.jobs")


def _job_update(cfg: Settings, job_id: str, **fields) -> None:
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            job_store.update_job(
                conn,
                job_id,
                now(),
                status=fields.get("status"),
                counters=fields.get("counters"),
                error=fields.get("error"),
            )
    finally:
        conn.close()


def _run_reindex(cfg: Settings, job_id: str) -> None:
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            counters = ingest(conn, cfg)
        finally:
            conn.close()
        _job_update(cfg, job_id, status="done", counters=counters)
    except Exception as exc:  # noqa: BLE001 - the job reports, it does not crash
        log.warning("reindex job failed: %s", exc)
        _job_update(cfg, job_id, status="failed", error=str(exc))


def start_reindex(cfg: Settings) -> dict:
    job_id = uuid.uuid4().hex[:12]
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            job_store.create_job(conn, job_id, "reindex", now())
    finally:
        conn.close()

    found = job(cfg, job_id)
    threading.Thread(
        target=_run_reindex, args=(cfg, job_id), name=f"reindex-{job_id}", daemon=True
    ).start()
    return found if found is not None else {
        "id": job_id,
        "kind": "reindex",
        "status": "running",
        "counters": None,
        "error": None,
    }


def job(cfg: Settings, job_id: str) -> dict | None:
    conn = sqlite.connect(cfg.db_path)
    try:
        return job_store.get_job(conn, job_id)
    finally:
        conn.close()
