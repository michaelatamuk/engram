"""Index statistics and readiness probes."""

from __future__ import annotations

import urllib.request

from ...config import Settings
from ...store.sqlite import catalog as catalog_store
from ...store.sqlite import meta as meta_store


def stats(conn, cfg: Settings) -> dict:
    data: dict = dict(meta_store.counts(conn))
    paths = {row["path"] for row in catalog_store.all_files(conn)}
    data.update(
        {
            "embedder": f"{cfg.embed_backend}:{cfg.embed_model}",
            "vault": str(cfg.vault),
            "index": str(cfg.db_path),
            "vault_name": cfg.vault.name,
            "obsidian": (cfg.vault / ".obsidian").is_dir(),
            "graph": cfg.graph,
            "welcome_only": paths <= {"README.md"},
        }
    )
    return data


def _reachable(base: str, key: str, timeout: float = 2.0) -> bool:
    request = urllib.request.Request(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"} if key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= response.status < 300
    except Exception:  # noqa: BLE001 - readiness is a yes/no
        return False


def readyz(conn, cfg: Settings) -> dict:
    checks: dict[str, bool] = {}
    checks["vault"] = cfg.vault.is_dir()
    checks["index"] = cfg.db_path.is_file()
    try:
        counts = dict(meta_store.counts(conn))
        checks["schema"] = True
    except Exception:  # noqa: BLE001
        counts = {"files": 0, "chunks": 0}
        checks["schema"] = False

    if cfg.embed_backend in {"api", "local"}:
        checks["model"] = _reachable(cfg.embed_base_url, cfg.embed_api_key)
    else:
        checks["model"] = True

    return {
        "ready": all(checks.values()),
        "checks": checks,
        "files": counts.get("files", 0),
        "passages": counts.get("chunks", 0),
    }
