"""Configuration, all through environment variables with sane defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent.parent


def _path(name: str, default: Path) -> Path:
    return Path(os.getenv(name) or default).expanduser().resolve()


def _int(name: str, default: int) -> int:
    return int(os.getenv(name) or default)


def _str(name: str, default: str) -> str:
    return os.getenv(name) or default


@dataclass(frozen=True, slots=True)
class Settings:
    vault: Path
    db_path: Path

    embed_backend: str          # hash | api | local
    embed_model: str
    embed_dim: int
    embed_base_url: str
    embed_api_key: str

    llm_base_url: str
    llm_model: str
    llm_api_key: str

    chunk_size: int
    chunk_overlap: int


def load() -> Settings:
    return Settings(
        vault=_path("ENGRAM_VAULT", PACKAGE_ROOT / "vault"),
        db_path=_path("ENGRAM_DB", PACKAGE_ROOT / "data" / "index.db"),
        embed_backend=_str("ENGRAM_EMBED", "api"),
        embed_model=_str("ENGRAM_EMBED_MODEL", "bge-m3"),
        embed_dim=_int("ENGRAM_EMBED_DIM", 1024),
        embed_base_url=_str("ENGRAM_EMBED_BASE_URL", "http://localhost:11434/v1"),
        embed_api_key=_str("ENGRAM_EMBED_API_KEY", "ollama"),
        llm_base_url=_str("ENGRAM_LLM_BASE_URL", "http://localhost:11434/v1"),
        llm_model=_str("ENGRAM_LLM_MODEL", "qwen2.5:14b"),
        llm_api_key=_str("ENGRAM_LLM_API_KEY", "ollama"),
        chunk_size=_int("ENGRAM_CHUNK_SIZE", 1200),
        chunk_overlap=_int("ENGRAM_CHUNK_OVERLAP", 200),
    )
