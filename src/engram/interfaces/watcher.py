"""Watch the vault and re-index when it changes.

The signature is stored in `meta`, so a restart does not trigger a pointless
full ingest. Polling beats a platform file watcher here: one implementation
for Windows, macOS and Linux, and no extra dependency.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from .. import api
from ..config import Settings
from ..log import get
from ..store import sqlite

log = get("watch")

SIGNATURE_KEY = "watch_signature"


def signature(vault: Path) -> tuple[int, float, int]:
    """Cheap fingerprint of the tree: file count, newest mtime, total size."""
    count = 0
    newest = 0.0
    size = 0
    for path in vault.rglob("*"):
        if not path.is_file():
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        count += 1
        newest = max(newest, stat.st_mtime)
        size += stat.st_size
    return count, round(newest, 3), size


def poll(cfg: Settings) -> dict[str, int] | None:
    """Ingest if the vault changed since the last poll. Returns counters or None."""
    current = list(signature(cfg.vault))
    conn = sqlite.connect(cfg.db_path)
    try:
        stored = sqlite.meta_get(conn, SIGNATURE_KEY)
        if stored is not None and json.loads(stored) == current:
            return None

        counters = api.ingest(conn, cfg)
        sqlite.meta_set(
            conn, SIGNATURE_KEY, json.dumps(list(signature(cfg.vault)))
        )
        conn.commit()
        log.debug("watch: %s", counters)
        return counters
    finally:
        conn.close()


class Watcher:
    """Background loop for `engram serve`; one ingest at a time via api's lock."""

    def __init__(self, cfg: Settings, interval: float = 2.0) -> None:
        self.cfg = cfg
        self.interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="engram-watch", daemon=True)

    def start(self) -> Watcher:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                poll(self.cfg)
            except Exception as exc:  # noqa: BLE001 - the watcher must not die
                log.warning("watch poll failed: %s", exc)
            self._stop.wait(self.interval)


def run(cfg: Settings, interval: float = 2.0, once: bool = False) -> int:
    if once:
        counters = poll(cfg)
        if counters is None:
            print("no changes")
        else:
            print(
                f"{counters['new']} new, {counters['updated']} updated, "
                f"{counters['removed']} removed, {counters['chunks']} chunks"
            )
        return 0

    print(f"watching {cfg.vault} every {interval:g}s (ctrl+c to stop)")
    watcher = Watcher(cfg, interval).start()
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        watcher.stop()
    return 0
