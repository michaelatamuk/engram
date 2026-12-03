"""Memory settings."""

from __future__ import annotations

from ..types import Setting

MEMORY_SETTINGS: tuple[Setting, ...] = (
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
)
