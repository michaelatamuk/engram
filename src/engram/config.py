"""Configuration. The only module that reads the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    home: Path
    vault: Path
    db_path: Path

    embed_backend: str
    embed_model: str
    embed_dim: int
    embed_base_url: str
    embed_api_key: str

    llm_base_url: str
    llm_model: str
    llm_api_key: str
    stt_model: str

    chunk_size: int
    chunk_overlap: int
    min_score: float | None
    aliases: Path
    rewrite: str

    token: str

    telegram_token: str
    entities: str
    salience: bool
    revisions_keep: int
    watch: bool
    watch_interval: float

    # Kill switches (ADR-0008 territory): a feature can always be turned off.
    rerank: bool
    rerank_backend: str
    rerank_model: str
    rerank_top: int
    memory: bool
    graph: bool
    pwa: bool


def _path(name: str, default: Path) -> Path:
    return Path(os.getenv(name) or default).expanduser().resolve()


def _int(name: str, default: int) -> int:
    return int(os.getenv(name) or default)


def _str(name: str, default: str) -> str:
    return os.getenv(name) or default


def _flag(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "off", "false", "no", "disabled"}


def _float_or_none(name: str) -> float | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return None
    return float(raw)


def _rerank() -> tuple[bool, str]:
    """`ENGRAM_RERANK` is both a kill switch and a backend selector.

    off | on (= llm) | fake | cross-encoder | llm
    """
    raw = (os.getenv("ENGRAM_RERANK") or "off").strip().lower()
    if raw in {"", "0", "off", "false", "no", "disabled"}:
        return False, "off"
    if raw in {"1", "on", "true", "yes"}:
        return True, "llm"
    return True, raw


def load(home: Path | None = None) -> Settings:
    """Read settings, rooted at ``home`` (ENGRAM_HOME, default: cwd)."""
    base = Path(home).expanduser().resolve() if home else _path("ENGRAM_HOME", Path.cwd())
    rerank_on, rerank_backend = _rerank()
    return Settings(
        home=base,
        vault=_path("ENGRAM_VAULT", base / "vault"),
        db_path=_path("ENGRAM_DB", base / "data" / "index.db"),
        embed_backend=_str("ENGRAM_EMBED", "api"),
        embed_model=_str("ENGRAM_EMBED_MODEL", "bge-m3"),
        embed_dim=_int("ENGRAM_EMBED_DIM", 1024),
        embed_base_url=_str("ENGRAM_EMBED_BASE_URL", "http://localhost:11434/v1"),
        embed_api_key=_str("ENGRAM_EMBED_API_KEY", "ollama"),
        llm_base_url=_str("ENGRAM_LLM_BASE_URL", "http://localhost:11434/v1"),
        llm_model=_str("ENGRAM_LLM_MODEL", "qwen2.5:14b"),
        llm_api_key=_str("ENGRAM_LLM_API_KEY", "ollama"),
        stt_model=_str("ENGRAM_STT_MODEL", "whisper-1"),
        chunk_size=_int("ENGRAM_CHUNK_SIZE", 1200),
        chunk_overlap=_int("ENGRAM_CHUNK_OVERLAP", 200),
        min_score=_float_or_none("ENGRAM_MIN_SCORE"),
        aliases=_path("ENGRAM_ALIASES", base / "config" / "aliases.toml"),
        rewrite=_str("ENGRAM_REWRITE", "rules"),
        token=_str("ENGRAM_TOKEN", ""),
        telegram_token=_str("ENGRAM_TELEGRAM_TOKEN", ""),
        watch=_flag("ENGRAM_WATCH"),
        watch_interval=float(os.getenv("ENGRAM_WATCH_INTERVAL") or 2.0),
        rerank=rerank_on,
        rerank_backend=rerank_backend,
        rerank_model=_str("ENGRAM_RERANK_MODEL", "BAAI/bge-reranker-v2-m3"),
        rerank_top=_int("ENGRAM_RERANK_TOP", 20),
        memory=_flag("ENGRAM_MEMORY"),
        entities=_str("ENGRAM_ENTITIES", "deterministic"),
        salience=_flag("ENGRAM_SALIENCE", False),
        revisions_keep=_int("ENGRAM_REVISIONS", 20),
        graph=_flag("ENGRAM_GRAPH"),
        pwa=_flag("ENGRAM_PWA"),
    )
