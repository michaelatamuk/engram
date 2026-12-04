"""Settings: the frozen value object and the only code that reads the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from . import registry as registry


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
    telegram_chat: str
    notify_daily: bool
    notify_time: str
    meeting_reminder_minutes: int
    imap_host: str
    imap_port: int
    imap_user: str
    imap_password: str
    imap_folder: str
    email_limit: int
    email_poll_minutes: int
    entities: str
    salience: bool
    revisions_keep: int
    watch: bool
    watch_interval: float

    theme: str
    text_size: str
    results_per_page: int
    answer_length: str
    answer_language: str
    daily_digest: bool
    digest_time: str
    weekly_review: bool
    allowed_hosts: str
    trust_proxy: bool
    rate_limit: int
    model_calls_per_query: int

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
    values, _ = registry.resolve(base)

    # ENGRAM_RERANK is both a switch and a backend selector (ADR-0008).
    rerank_on = values["rerank"]
    rerank_backend = values["rerank_backend"]
    raw_rerank = os.getenv("ENGRAM_RERANK")
    if raw_rerank is not None:
        rerank_on, rerank_backend = _rerank()

    return Settings(
        home=base,
        vault=values["vault"],
        db_path=_path("ENGRAM_DB", base / "data" / "index.db"),
        embed_backend=values["embed_backend"],
        embed_model=values["embed_model"],
        embed_dim=values["embed_dim"],
        embed_base_url=values["embed_base_url"],
        embed_api_key=values["embed_api_key"],
        llm_base_url=values["llm_base_url"],
        llm_model=values["llm_model"],
        llm_api_key=values["llm_api_key"],
        stt_model=values["stt_model"],
        chunk_size=values["chunk_size"],
        chunk_overlap=values["chunk_overlap"],
        min_score=values["min_score"],
        aliases=values["aliases"],
        rewrite=values["rewrite"],
        token=values["token"],
        telegram_token=values["telegram_token"],
        telegram_chat=values["telegram_chat"],
        notify_daily=values["notify_daily"],
        notify_time=values["notify_time"],
        meeting_reminder_minutes=values["meeting_reminder_minutes"],
        imap_host=values["imap_host"],
        imap_port=values["imap_port"],
        imap_user=values["imap_user"],
        imap_password=values["imap_password"],
        imap_folder=values["imap_folder"],
        email_limit=values["email_limit"],
        email_poll_minutes=values["email_poll_minutes"],
        watch=values["watch"],
        watch_interval=values["watch_interval"],
        rerank=rerank_on,
        rerank_backend=rerank_backend,
        rerank_model=values["rerank_model"],
        rerank_top=values["rerank_top"],
        memory=values["memory"],
        entities=values["entities"],
        salience=values["salience"],
        revisions_keep=values["revisions_keep"],
        graph=values["graph"],
        pwa=values["pwa"],
        theme=values["theme"],
        text_size=values["text_size"],
        results_per_page=values["results_per_page"],
        answer_length=values["answer_length"],
        answer_language=values["answer_language"],
        daily_digest=values["daily_digest"],
        digest_time=values["digest_time"],
        weekly_review=values["weekly_review"],
        allowed_hosts=values["allowed_hosts"],
        trust_proxy=values["trust_proxy"],
        rate_limit=values["rate_limit"],
        model_calls_per_query=values["model_calls_per_query"],
    )
