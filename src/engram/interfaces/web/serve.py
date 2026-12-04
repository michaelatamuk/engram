"""The uvicorn runner and the small background loops around it."""

from __future__ import annotations

import socket
import threading
import webbrowser
from contextlib import closing
from datetime import UTC, datetime

import uvicorn

from ... import api
from ...config import Settings
from ...config import load as load_config
from ...store import sqlite
from ...store.sqlite import meta as meta_store
from .asgi import create_app


def _daily_digest(cfg: Settings, stop: threading.Event | None = None) -> None:
    """Write one digest note a day at the configured time (S11.7)."""
    stop = stop or threading.Event()
    written = ""
    while not stop.is_set():
        try:
            current = load_config(home=cfg.home)
            now = datetime.now(UTC).astimezone()
            today = now.date().isoformat()
            if (
                current.daily_digest
                and written != today
                and now.strftime("%H:%M") >= current.digest_time
            ):
                with closing(sqlite.connect(current.db_path)) as conn:
                    data = api.digest(conn, current)
                api.write_digest(current, data)
                written = today
        except Exception:  # noqa: BLE001 - a digest must not stop the app
            pass
        if stop.wait(60):
            return


def _weekly_loop(cfg: Settings, stop: threading.Event | None = None) -> None:
    """Write one weekly review note on Monday after the digest time."""
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            current = load_config(home=cfg.home)
            now = datetime.now(UTC).astimezone()
            with closing(sqlite.connect(current.db_path)) as conn:
                last = meta_store.meta_get(conn, "weekly.last") or ""
            if current.weekly_review and api.weekly_review_due(
                now, last, current.digest_time
            ):
                api.weekly_review(current)
                iso = now.isocalendar()
                week = f"{iso.year}-W{iso.week:02d}"
                with closing(sqlite.connect(current.db_path)) as conn:
                    meta_store.meta_set(conn, "weekly.last", week)
                    conn.commit()
        except Exception:  # noqa: BLE001 - a review must not stop the app
            pass
        if stop.wait(60):
            return


def _notify_due(now: datetime, sent: str, at: str) -> bool:
    return sent != now.date().isoformat() and now.strftime("%H:%M") >= at


def _daily_notify(cfg: Settings, stop: threading.Event | None = None) -> None:
    """Send the short due list once a day over Telegram when enabled."""
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            current = load_config(home=cfg.home)
            now = datetime.now(UTC).astimezone()
            chat = current.telegram_chat.strip()
            at = current.notify_time
            if current.notify_daily and current.telegram_token and chat:
                with closing(sqlite.connect(current.db_path)) as conn:
                    sent = meta_store.meta_get(conn, "notify.last_sent") or ""
                    due = _notify_due(now, sent, at)
                    text = api.notify_text(conn, current) if due else ""
                if due:
                    if "Nothing due today" not in text:
                        from ..telegram import HttpTransport

                        HttpTransport(current.telegram_token).send_message(
                            chat, text
                        )
                    with closing(sqlite.connect(current.db_path)) as conn:
                        meta_store.meta_set(
                            conn, "notify.last_sent", now.date().isoformat()
                        )
                        conn.commit()
        except Exception:  # noqa: BLE001 - notify must not stop the app
            pass
        if stop.wait(60):
            return


def _email_loop(cfg: Settings, stop: threading.Event | None = None) -> None:
    """Pull IMAP on the configured interval while the app is running."""
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            current = load_config(home=cfg.home)
            if current.email_poll_minutes > 0 and api.email_due(current):
                error = ""
                try:
                    api.pull_email(current)
                except Exception as exc:  # noqa: BLE001 - retry next time
                    error = str(exc)
                api.mark_email_pull(current, error)
        except Exception:  # noqa: BLE001 - email must not stop the app
            pass
        if stop.wait(60):
            return


def _research_loop(cfg: Settings, stop: threading.Event | None = None) -> None:
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            current = load_config(home=cfg.home)
            api.run_research(current)
        except Exception:  # noqa: BLE001 - research must not stop the app
            pass
        if stop.wait(1800):
            return


def serve(
    cfg: Settings | None = None,
    host: str = "127.0.0.1",
    port: int = 7843,
    open_browser: bool = False,
) -> None:
    """Run the FastAPI app with uvicorn, keeping the original CLI output."""
    cfg = cfg or load_config()
    app = create_app(cfg)

    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    family, type_, proto, _, address = infos[0]
    sock = socket.socket(family, type_, proto)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(address)
    except OSError:
        if port == 0:
            sock.close()
            raise
        print(f"port {port} is busy, taking a free one")
        sock.close()
        sock = socket.socket(family, type_, proto)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((address[0], 0))
    sock.listen(2048)
    actual = sock.getsockname()[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{shown}:{actual}/"

    print(f"engram ui  {url}")
    print(f"bind       {host}:{actual}   auth: {'on' if cfg.token else 'off'}")
    print(f"vault      {cfg.vault}")

    watcher = None
    stop = threading.Event()
    if cfg.watch:
        from ..watcher import Watcher

        watcher = Watcher(cfg, cfg.watch_interval).start()
        print(f"watch      on ({cfg.watch_interval:g}s)")

    if cfg.daily_digest:
        threading.Thread(
            target=_daily_digest, args=(cfg, stop), daemon=True
        ).start()
        print("digest     one note a day")

    threading.Thread(target=_weekly_loop, args=(cfg, stop), daemon=True).start()
    if cfg.weekly_review:
        print(f"weekly     Mondays after {cfg.digest_time}")

    threading.Thread(target=_research_loop, args=(cfg, stop), daemon=True).start()
    threading.Thread(target=_email_loop, args=(cfg, stop), daemon=True).start()
    if cfg.email_poll_minutes > 0:
        print(f"email      every {cfg.email_poll_minutes} min")

    threading.Thread(target=_daily_notify, args=(cfg, stop), daemon=True).start()
    if cfg.notify_daily:
        print(f"notify     Telegram at {cfg.notify_time}")

    print("ctrl+c to stop")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    config = uvicorn.Config(
        app,
        host=host,
        port=actual,
        log_level="warning",
        access_log=False,
        proxy_headers=False,
        server_header=False,
        workers=1,
    )
    server = uvicorn.Server(config)
    try:
        server.run(sockets=[sock])
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        stop.set()
        if watcher is not None:
            watcher.stop()
        sock.close()


__all__ = ["serve"]
