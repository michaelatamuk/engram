"""The background watcher used by ``engram serve`` and the CLI ``watch`` loop."""

from __future__ import annotations

import threading
import time

from ...config import Settings
from ...log import get
from .poll import poll

log = get("watch")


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
