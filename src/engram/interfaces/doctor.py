"""Health checks behind `engram doctor`.

Each check is independent and returns one line the user can act on. The
checks never raise: a broken environment is the thing being diagnosed.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from .. import __version__
from ..config import Settings
from ..store import sqlite

OK = "ok"
WARN = "warn"
FAIL = "fail"


@dataclass(slots=True)
class Check:
    name: str
    status: str
    detail: str


def _reachable(base_url: str, timeout: float = 1.5) -> tuple[bool, str]:
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    url = base_url.rstrip("/") + "/models"
    try:
        with urlopen(Request(url), timeout=timeout) as response:
            return True, f"HTTP {response.status}"
    except HTTPError as exc:
        # The host answered; the path may simply not exist on this provider.
        return exc.code < 500, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001 - any transport failure is a fail
        return False, type(exc).__name__


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".engram-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def run(cfg: Settings) -> list[Check]:
    checks: list[Check] = []

    py = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks.append(Check("python", OK if sys.version_info >= (3, 11) else FAIL, py))
    checks.append(Check("version", OK, __version__))

    checks.append(
        Check("home", OK if _writable(cfg.home) else FAIL, str(cfg.home))
    )

    if cfg.vault.exists() and not cfg.vault.is_dir():
        checks.append(Check("vault", FAIL, f"not a directory: {cfg.vault}"))
    else:
        status = OK if _writable(cfg.vault) else FAIL
        checks.append(Check("vault", status, str(cfg.vault)))

    try:
        conn = sqlite.connect(cfg.db_path)
        counts = sqlite.counts(conn)
        stored = sqlite.meta_get(conn, "embed_model")
        conn.close()
        checks.append(
            Check(
                "index",
                OK,
                f"{str(cfg.db_path)} ({counts['files']} files, {counts['chunks']} chunks)",
            )
        )
    except Exception as exc:  # noqa: BLE001
        checks.append(Check("index", FAIL, f"{type(exc).__name__}: {exc}"))
        stored = None

    current = f"{cfg.embed_backend}:{cfg.embed_model}:{cfg.embed_dim}"
    if stored and stored != current:
        checks.append(
            Check("embedder", FAIL, f"index built with {stored}, config says {current}")
        )
    elif cfg.embed_backend == "hash":
        checks.append(Check("embedder", OK, f"{cfg.embed_model} (no network needed)"))
    elif cfg.embed_backend == "local":
        try:
            import sentence_transformers  # noqa: F401

            checks.append(Check("embedder", OK, f"{cfg.embed_model} (local)"))
        except ImportError:
            checks.append(
                Check("embedder", FAIL, "sentence-transformers is not installed")
            )
    else:
        reachable, detail = _reachable(cfg.embed_base_url)
        checks.append(
            Check(
                "embedder",
                OK if reachable else FAIL,
                f"{cfg.embed_model} at {cfg.embed_base_url} ({detail})",
            )
        )

    reachable, detail = _reachable(cfg.llm_base_url)
    checks.append(
        Check(
            "answers",
            OK if reachable else WARN,
            f"{cfg.llm_model} at {cfg.llm_base_url} ({detail})"
            + ("" if reachable else "; search still works"),
        )
    )

    checks.append(
        Check(
            "auth",
            OK,
            "token set" if cfg.token else "no token (localhost only)",
        )
    )

    features = " ".join(
        f"{name}={'on' if enabled else 'off'}"
        for name, enabled in (
            ("rerank", cfg.rerank),
            ("memory", cfg.memory),
            ("graph", cfg.graph),
            ("pwa", cfg.pwa),
        )
    )
    checks.append(Check("features", OK, features))
    if cfg.rerank:
        checks.append(Check("reranker", OK, cfg.rerank_backend))

    return checks


def worst(checks: list[Check]) -> str:
    if any(check.status == FAIL for check in checks):
        return FAIL
    if any(check.status == WARN for check in checks):
        return WARN
    return OK
