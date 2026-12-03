"""The single registry of settings.

CLI, API and GUI read this list. Labels and help are primary copy: keep them
free of implementation words (see docs/gui.md for the dictionary).
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, replace
from dataclasses import field as dc_field
from pathlib import Path
from typing import Any

from .core.errors import EngramError

SETTINGS_VERSION = 1
SETTINGS_FILE = "settings.toml"


class SettingError(EngramError):
    """A setting name or value a person can fix."""


@dataclass(frozen=True, slots=True)
class Setting:
    key: str
    field: str
    label: str
    help: str
    group: str
    level: str = "simple"
    kind: str = "text"
    default: Any = ""
    env: str = ""
    choices: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    restart: bool = False
    secret: bool = False
    hot: bool = True
    unit: str = ""
    impact: str = ""
    default_factory: Callable[[Path], Any] | None = dc_field(default=None, repr=False)

    def default_value(self, home: Path) -> Any:
        if self.default_factory is not None:
            return self.default_factory(home)
        return self.default


def _home_path(name: str) -> Callable[[Path], Path]:
    return lambda home: home / name


GROUPS = (
    "Appearance",
    "Search",
    "Answers",
    "Notes and indexing",
    "Memory",
    "Privacy",
    "Server",
    "How meaning is compared",
)

SETTINGS: tuple[Setting, ...] = (
    Setting(
        key="appearance.theme",
        field="theme",
        label="Theme",
        help="Light, dark, or follow the system.",
        group="Appearance",
        kind="choice",
        choices=("system", "light", "dark"),
        default="system",
        env="ENGRAM_THEME",
    ),
    Setting(
        key="appearance.text_size",
        field="text_size",
        label="Text size",
        help="Make notes and answers easier to read.",
        group="Appearance",
        kind="choice",
        choices=("small", "medium", "large"),
        default="medium",
        env="ENGRAM_TEXT_SIZE",
    ),
    Setting(
        key="search.results_per_page",
        field="results_per_page",
        label="Results per page",
        help="How many passages appear after a search.",
        group="Search",
        kind="int",
        default=5,
        minimum=1,
        maximum=50,
        env="ENGRAM_RESULTS",
    ),
    Setting(
        key="search.smarter_ranking",
        field="rerank",
        label="Smarter ranking",
        help="Use the answer model to reorder results. Slower, sometimes better.",
        group="Search",
        kind="bool",
        default=False,
        impact="Smarter ranking is used on the next search.",
    ),
    Setting(
        key="search.ranking_engine",
        field="rerank_backend",
        label="How results are reordered",
        help="The method used when smarter ranking is on.",
        group="Search",
        level="advanced",
        kind="choice",
        choices=("llm", "fake", "cross-encoder"),
        default="llm",
    ),
    Setting(
        key="search.ranking_model",
        field="rerank_model",
        label="Reordering model",
        help="The model name used by smarter ranking.",
        group="Search",
        level="advanced",
        kind="text",
        default="BAAI/bge-reranker-v2-m3",
        env="ENGRAM_RERANK_MODEL",
    ),
    Setting(
        key="search.ranking_depth",
        field="rerank_top",
        label="How many results to reorder",
        help="A larger number costs more time.",
        group="Search",
        level="advanced",
        kind="int",
        default=20,
        minimum=1,
        maximum=100,
        env="ENGRAM_RERANK_TOP",
    ),
    Setting(
        key="search.minimum_relevance",
        field="min_score",
        label="Minimum relevance",
        help="Hide weak matches. Leave empty for no floor.",
        group="Search",
        level="advanced",
        kind="nullable_float",
        default=None,
        minimum=0.0,
        maximum=1.0,
        env="ENGRAM_MIN_SCORE",
    ),
    Setting(
        key="search.model_calls",
        field="model_calls_per_query",
        label="Model calls per question",
        help="A ceiling for optional help, so one question cannot run away.",
        group="Search",
        level="advanced",
        kind="int",
        default=3,
        minimum=1,
        maximum=10,
        env="ENGRAM_MODEL_BUDGET",
    ),
    Setting(
        key="search.query_rewrite",
        field="rewrite",
        label="Query rewriting",
        help="Expand a question into a few search variants.",
        group="Search",
        level="advanced",
        kind="choice",
        choices=("rules", "off", "llm"),
        default="rules",
        env="ENGRAM_REWRITE",
    ),
    Setting(
        key="answers.model",
        field="llm_model",
        label="Answer model",
        help="The model that writes answers and summaries.",
        group="Answers",
        kind="text",
        default="qwen2.5:14b",
        env="ENGRAM_LLM_MODEL",
    ),
    Setting(
        key="answers.endpoint",
        field="llm_base_url",
        label="Answer service address",
        help="Where the answer model runs.",
        group="Answers",
        level="advanced",
        kind="text",
        default="http://localhost:11434/v1",
        env="ENGRAM_LLM_BASE_URL",
    ),
    Setting(
        key="answers.api_key",
        field="llm_api_key",
        label="Answer service key",
        help="Only needed when the service asks for one.",
        group="Answers",
        level="advanced",
        kind="secret",
        default="ollama",
        env="ENGRAM_LLM_API_KEY",
        secret=True,
    ),
    Setting(
        key="answers.length",
        field="answer_length",
        label="Answer length",
        help="Short answers cite less; long answers explain more.",
        group="Answers",
        kind="choice",
        choices=("short", "medium", "long"),
        default="medium",
        env="ENGRAM_ANSWER_LENGTH",
    ),
    Setting(
        key="answers.language",
        field="answer_language",
        label="Language of answers",
        help="Keep answers in one language, or follow the question.",
        group="Answers",
        kind="choice",
        choices=("auto", "english", "russian", "spanish", "german", "french"),
        default="auto",
        env="ENGRAM_ANSWER_LANGUAGE",
    ),
    Setting(
        key="answers.voice_model",
        field="stt_model",
        label="Voice-to-text model",
        help="Used when you record a note in the browser.",
        group="Answers",
        level="advanced",
        kind="text",
        default="whisper-1",
        env="ENGRAM_STT_MODEL",
    ),
    Setting(
        key="notes.folder",
        field="vault",
        label="Where notes live",
        help="The folder engram reads and writes.",
        group="Notes and indexing",
        kind="path",
        default_factory=lambda home: home / "vault",
        env="ENGRAM_VAULT",
        restart=True,
        impact="The app restarts with a different notes folder.",
    ),
    Setting(
        key="notes.auto_index",
        field="watch",
        label="Auto-index changes",
        help="Notice edits made outside engram and update search data.",
        group="Notes and indexing",
        kind="bool",
        default=False,
        env="ENGRAM_WATCH",
        restart=True,
        impact="Takes effect after a restart.",
    ),
    Setting(
        key="notes.daily_digest",
        field="daily_digest",
        label="Daily digest",
        help="Write a digest note once a day while the app is running.",
        group="Notes and indexing",
        kind="bool",
        default=False,
        env="ENGRAM_DAILY_DIGEST",
        restart=True,
        impact="Takes effect after a restart.",
    ),
    Setting(
        key="notes.digest_time",
        field="digest_time",
        label="Time of the daily digest",
        help="Use 24-hour time, for example 08:00.",
        group="Notes and indexing",
        level="advanced",
        kind="time",
        default="08:00",
        env="ENGRAM_DIGEST_TIME",
    ),
    Setting(
        key="notes.passage_size",
        field="chunk_size",
        label="Passage size",
        help="How much text is compared at once. Larger keeps more context.",
        group="Notes and indexing",
        level="advanced",
        kind="int",
        default=1200,
        minimum=200,
        maximum=4000,
        env="ENGRAM_CHUNK_SIZE",
        impact="Changing this re-analyses {passages} passages.",
    ),
    Setting(
        key="notes.passage_overlap",
        field="chunk_overlap",
        label="Passage overlap",
        help="How much neighbouring passages share.",
        group="Notes and indexing",
        level="advanced",
        kind="int",
        default=200,
        minimum=0,
        maximum=1000,
        env="ENGRAM_CHUNK_OVERLAP",
        impact="Changing this re-analyses {passages} passages.",
    ),
    Setting(
        key="notes.keep_revisions",
        field="revisions_keep",
        label="Revisions kept per note",
        help="Older versions are pruned beyond this number.",
        group="Notes and indexing",
        level="advanced",
        kind="int",
        default=20,
        minimum=1,
        maximum=200,
        env="ENGRAM_REVISIONS",
    ),
    Setting(
        key="notes.aliases",
        field="aliases",
        label="Alias file",
        help="A file mapping nicknames to canonical terms.",
        group="Notes and indexing",
        level="advanced",
        kind="path",
        default_factory=lambda home: home / "config" / "aliases.toml",
        env="ENGRAM_ALIASES",
    ),
    Setting(
        key="memory.enabled",
        field="memory",
        label="Remember people and projects",
        help="Track mentions and build a timeline of each one.",
        group="Memory",
        kind="bool",
        default=True,
        env="ENGRAM_MEMORY",
    ),
    Setting(
        key="memory.salience",
        field="salience",
        label="Highlight important notes",
        help="Rank notes by how often they are opened and cited.",
        group="Memory",
        level="advanced",
        kind="bool",
        default=False,
        env="ENGRAM_SALIENCE",
    ),
    Setting(
        key="memory.entities",
        field="entities",
        label="How names are found",
        help="Rules are fast and offline; the model understands more.",
        group="Memory",
        level="advanced",
        kind="choice",
        choices=("deterministic", "llm"),
        default="deterministic",
        env="ENGRAM_ENTITIES",
    ),
    Setting(
        key="privacy.link_graph",
        field="graph",
        label="Show the link graph",
        help="Draw links between notes. Turn off on very large vaults.",
        group="Privacy",
        kind="bool",
        default=True,
        env="ENGRAM_GRAPH",
    ),
    Setting(
        key="privacy.telegram_token",
        field="telegram_token",
        label="Telegram bot token",
        help="Lets you capture notes from a Telegram chat.",
        group="Privacy",
        level="advanced",
        kind="secret",
        default="",
        env="ENGRAM_TELEGRAM_TOKEN",
        secret=True,
    ),
    Setting(
        key="privacy.offline_app",
        field="pwa",
        label="Install as an app",
        help="Allow the browser to keep a small offline shell.",
        group="Privacy",
        level="advanced",
        kind="bool",
        default=True,
        env="ENGRAM_PWA",
    ),
    Setting(
        key="server.password",
        field="token",
        label="Password for the web app",
        help="Ask for this password before showing notes.",
        group="Server",
        kind="secret",
        default="",
        env="ENGRAM_TOKEN",
        secret=True,
        restart=True,
        impact="Takes effect after a restart.",
    ),
    Setting(
        key="server.allowed_hosts",
        field="allowed_hosts",
        label="Allowed web addresses",
        help="Comma-separated hostnames; empty allows localhost only.",
        group="Server",
        level="advanced",
        kind="text",
        default="",
        env="ENGRAM_ALLOWED_HOSTS",
    ),
    Setting(
        key="server.trust_proxy",
        field="trust_proxy",
        label="Trust a reverse proxy",
        help="Read the visitor address from the proxy header.",
        group="Server",
        level="advanced",
        kind="bool",
        default=False,
        env="ENGRAM_TRUST_PROXY",
    ),
    Setting(
        key="server.rate_limit",
        field="rate_limit",
        label="Requests per minute",
        help="A ceiling for model-spending calls from one address.",
        group="Server",
        level="advanced",
        kind="int",
        default=60,
        minimum=1,
        maximum=10000,
        env="ENGRAM_RATE_LIMIT",
    ),
    Setting(
        key="server.watch_interval",
        field="watch_interval",
        label="Check for edits every",
        help="Seconds between checks when auto-index is on.",
        group="Server",
        level="advanced",
        kind="float",
        default=2.0,
        minimum=0.5,
        maximum=300.0,
        env="ENGRAM_WATCH_INTERVAL",
        unit="seconds",
        restart=True,
    ),
    Setting(
        key="meaning.backend",
        field="embed_backend",
        label="How meaning is compared",
        help="A local engine, a service, or exact words only.",
        group="How meaning is compared",
        level="advanced",
        kind="choice",
        choices=("api", "local", "hash"),
        default="api",
        env="ENGRAM_EMBED",
        impact="Changing this re-analyses {passages} passages.",
    ),
    Setting(
        key="meaning.model",
        field="embed_model",
        label="Meaning model",
        help="The model that turns text into comparable numbers.",
        group="How meaning is compared",
        level="advanced",
        kind="text",
        default="bge-m3",
        env="ENGRAM_EMBED_MODEL",
        impact="Changing this re-analyses {passages} passages.",
    ),
    Setting(
        key="meaning.dimensions",
        field="embed_dim",
        label="Meaning detail",
        help="Larger keeps finer distinctions and uses more memory.",
        group="How meaning is compared",
        level="advanced",
        kind="int",
        default=1024,
        minimum=32,
        maximum=8192,
        env="ENGRAM_EMBED_DIM",
        impact="Changing this re-analyses {passages} passages.",
    ),
    Setting(
        key="meaning.endpoint",
        field="embed_base_url",
        label="Meaning service address",
        help="Where the meaning model runs.",
        group="How meaning is compared",
        level="advanced",
        kind="text",
        default="http://localhost:11434/v1",
        env="ENGRAM_EMBED_BASE_URL",
    ),
    Setting(
        key="meaning.api_key",
        field="embed_api_key",
        label="Meaning service key",
        help="Only needed when the service asks for one.",
        group="How meaning is compared",
        level="advanced",
        kind="secret",
        default="ollama",
        env="ENGRAM_EMBED_API_KEY",
        secret=True,
    ),
)

BY_KEY = {setting.key: setting for setting in SETTINGS}
BY_FIELD = {setting.field: setting for setting in SETTINGS}
SECRET_KEYS = {setting.key for setting in SETTINGS if setting.secret}
RESTART_FIELDS = {setting.field for setting in SETTINGS if setting.restart}


def settings_file(home: Path) -> Path:
    return home / SETTINGS_FILE


def parse_value(setting: Setting, raw: Any) -> Any:
    """Convert a file, environment or form value, with a human error."""
    if setting.kind == "bool":
        if isinstance(raw, bool):
            return raw
        text = str(raw).strip().lower()
        if text in {"1", "on", "true", "yes", "enabled"}:
            return True
        if text in {"0", "off", "false", "no", "disabled", ""}:
            return False
        raise SettingError(f"{setting.label} must be on or off.")

    if setting.kind == "int":
        try:
            number = int(str(raw).strip())
        except (TypeError, ValueError):
            raise SettingError(
                f"{setting.label} must be a whole number."
            ) from None
        if setting.minimum is not None and number < setting.minimum:
            raise SettingError(
                f"{setting.label} must be at least {int(setting.minimum)}."
            )
        if setting.maximum is not None and number > setting.maximum:
            raise SettingError(
                f"{setting.label} must be at most {int(setting.maximum)}."
            )
        return number

    if setting.kind == "float":
        try:
            fraction = float(str(raw).strip())
        except (TypeError, ValueError):
            raise SettingError(f"{setting.label} must be a number.") from None
        if setting.minimum is not None and fraction < setting.minimum:
            raise SettingError(
                f"{setting.label} must be at least {setting.minimum:g}."
            )
        if setting.maximum is not None and fraction > setting.maximum:
            raise SettingError(
                f"{setting.label} must be at most {setting.maximum:g}."
            )
        return fraction

    if setting.kind == "nullable_float":
        text = "" if raw is None else str(raw).strip()
        if not text:
            return None
        return parse_value(replace(setting, kind="float"), text)

    if setting.kind == "time":
        text = str(raw).strip()
        try:
            hour, minute = (int(part) for part in text.split(":", 1))
        except (ValueError, TypeError):
            raise SettingError(
                f"{setting.label} must look like 08:00."
            ) from None
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise SettingError(f"{setting.label} must look like 08:00.")
        return f"{hour:02d}:{minute:02d}"

    if setting.kind == "choice":
        text = str(raw).strip().lower()
        if text not in setting.choices:
            options = ", ".join(setting.choices)
            raise SettingError(f"{setting.label} must be one of: {options}.")
        return text

    if setting.kind == "path":
        text = str(raw).strip()
        if not text:
            raise SettingError(f"{setting.label} cannot be empty.")
        return Path(text).expanduser().resolve()

    return "" if raw is None else str(raw)


def parse_document(text: str) -> dict[str, Any]:
    """Flatten and validate a settings file, returning technical key -> value."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SettingError(f"The settings file is not valid TOML: {exc}") from exc

    version = int(data.pop("schema_version", SETTINGS_VERSION))
    if version > SETTINGS_VERSION:
        raise SettingError(
            "This settings file was written by a newer version of engram."
        )

    flat: dict[str, Any] = {}
    for group, values in data.items():
        if isinstance(values, dict):
            for name, value in values.items():
                flat[f"{group}.{name}"] = value
        else:
            flat[str(group)] = values

    unknown = [key for key in flat if key not in BY_KEY]
    if unknown:
        raise SettingError(
            "Unknown setting: " + ", ".join(sorted(unknown)[:5])
        )
    return {key: parse_value(BY_KEY[key], value) for key, value in flat.items()}


def read_file(home: Path) -> tuple[dict[str, Any], int]:
    path = settings_file(home)
    if not path.is_file():
        return {}, SETTINGS_VERSION
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SettingError(f"Cannot read {path.name}: {exc}") from exc
    return parse_document(text), SETTINGS_VERSION


def resolve(home: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """Defaults < settings.toml < environment. Also returns the source."""
    stored, _ = read_file(home)
    values: dict[str, Any] = {}
    sources: dict[str, str] = {}

    for setting in SETTINGS:
        env_value = os.getenv(setting.env) if setting.env else None
        if env_value not in (None, ""):
            values[setting.field] = parse_value(setting, env_value)
            sources[setting.key] = "environment"
        elif setting.key in stored:
            values[setting.field] = parse_value(setting, stored[setting.key])
            sources[setting.key] = "file"
        else:
            values[setting.field] = setting.default_value(home)
            sources[setting.key] = "default"

    raw_rerank = os.getenv("ENGRAM_RERANK")
    if raw_rerank is not None:
        text = raw_rerank.strip().lower()
        if text in {"", "0", "off", "false", "no", "disabled"}:
            values["rerank"] = False
            values["rerank_backend"] = "off"
        elif text in {"1", "on", "true", "yes"}:
            values["rerank"] = True
            values["rerank_backend"] = "llm"
        else:
            values["rerank"] = True
            values["rerank_backend"] = text
        sources["search.smarter_ranking"] = "environment"
        sources["search.ranking_engine"] = "environment"

    return values, sources


def file_values(home: Path) -> dict[str, Any]:
    stored, _ = read_file(home)
    return {
        setting.key: parse_value(setting, stored[setting.key])
        for setting in SETTINGS
        if setting.key in stored
    }


def _toml_value(value: Any) -> str:
    if value is None:
        return '""'
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def _group_prefix(group: str) -> str:
    for setting in SETTINGS:
        if setting.group == group:
            return setting.key.split(".", 1)[0]
    return group.lower()


def dump(home: Path, values: dict[str, Any] | None = None) -> str:
    """Render the file. `values` maps technical keys to values."""
    current = file_values(home) if values is None else values
    lines = [f"schema_version = {SETTINGS_VERSION}", ""]
    for group in GROUPS:
        entries = [s for s in SETTINGS if s.group == group and s.key in current]
        if not entries:
            continue
        lines.append(f"[{_group_prefix(group)}]")
        for setting in entries:
            name = setting.key.split(".", 1)[1]
            lines.append(f"{name} = {_toml_value(current[setting.key])}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write(home: Path, updates: dict[str, Any], surface: str = "cli") -> dict[str, Any]:
    """Validate and atomically merge `updates` (technical key -> value)."""
    stored = file_values(home)
    env_locked = {
        setting.key
        for setting in SETTINGS
        if setting.env and os.getenv(setting.env) not in (None, "")
    }
    if os.getenv("ENGRAM_RERANK"):
        env_locked.update({"search.smarter_ranking", "search.ranking_engine"})

    changes: dict[str, dict[str, Any]] = {}
    for key, raw in updates.items():
        setting = BY_KEY.get(key)
        if setting is None:
            raise SettingError(f"Unknown setting: {key}")
        if key in env_locked:
            raise SettingError(
                f"{setting.label} is fixed by the environment and cannot be changed here."
            )
        value = parse_value(setting, raw)
        before = stored.get(key, setting.default_value(home))
        if before != value:
            changes[key] = {"from": before, "to": value}
            stored[key] = value

    home.mkdir(parents=True, exist_ok=True)
    path = settings_file(home)
    temporary = path.with_suffix(".toml.tmp")
    temporary.write_text(dump(home, stored), encoding="utf-8")
    if any(setting.secret for setting in SETTINGS if setting.key in stored):
        with suppress(OSError):  # Windows has no POSIX bits; the file is still user-scoped
            temporary.chmod(0o600)
    temporary.replace(path)

    return {"changes": changes, "file": str(path), "surface": surface}


def backup(home: Path) -> Path | None:
    path = settings_file(home)
    if not path.is_file():
        return None
    target = path.with_suffix(".toml.bak")
    target.write_bytes(path.read_bytes())
    return target


def remove(home: Path, key: str) -> dict[str, Any]:
    setting = BY_KEY.get(key)
    if setting is None:
        raise SettingError(f"Unknown setting: {key}")
    if setting.env and os.getenv(setting.env) not in (None, ""):
        raise SettingError(
            f"{setting.label} is fixed by the environment and cannot be changed here."
        )
    stored = file_values(home)
    before = stored.pop(key, None)
    path = settings_file(home)
    if before is not None:
        path.write_text(dump(home, stored), encoding="utf-8")
    return {"key": key, "removed": before is not None}


def describe(home: Path, reveal: bool = False) -> list[dict[str, Any]]:
    values, sources = resolve(home)
    out: list[dict[str, Any]] = []
    for setting in SETTINGS:
        value = values[setting.field]
        if setting.secret:
            shown = value if reveal else ("set" if value else "")
            output_value: Any = shown
        elif isinstance(value, Path):
            output_value = str(value)
        else:
            output_value = value

        out.append(
            {
                "key": setting.key,
                "label": setting.label,
                "help": setting.help,
                "group": setting.group,
                "level": setting.level,
                "kind": setting.kind,
                "value": output_value,
                "default": (
                    str(setting.default_value(home))
                    if isinstance(setting.default_value(home), Path)
                    else setting.default_value(home)
                ),
                "choices": list(setting.choices),
                "minimum": setting.minimum,
                "maximum": setting.maximum,
                "unit": setting.unit,
                "restart": setting.restart,
                "secret": setting.secret,
                "is_set": bool(value) if setting.secret else True,
                "source": sources[setting.key],
                "locked": sources[setting.key] == "environment",
                "impact": setting.impact,
            }
        )
    return out
