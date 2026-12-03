"""Query text plus structured filters.

`tag:ops after:2026-01-01 backup restore` splits into filters and free text.
Unknown `key:value` pairs stay in the text so a colon in a sentence is safe.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_WORD = re.compile(r"\w+", re.UNICODE)
_KEYS = {"path", "tag", "after", "before"}

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "of", "on", "or", "that",
    "the", "this", "to", "was", "we", "were", "what", "when", "where", "why",
    "with",
}


def fts_query(query: str) -> str:
    """Every token as a quoted phrase, so FTS5 syntax can never throw."""
    tokens = _WORD.findall(query)
    if not tokens:
        return '""'
    return " OR ".join(f'"{token}"' for token in tokens)


@dataclass(frozen=True, slots=True)
class Filters:
    path: str | None = None
    tags: tuple[str, ...] = ()
    after: str | None = None
    before: str | None = None

    def any(self) -> bool:
        return bool(self.path or self.tags or self.after or self.before)


@dataclass(frozen=True, slots=True)
class ParsedQuery:
    text: str
    filters: Filters


def parse(raw: str) -> ParsedQuery:
    words: list[str] = []
    path: str | None = None
    after: str | None = None
    before: str | None = None
    tags: list[str] = []

    for word in raw.split():
        key, separator, value = word.partition(":")
        if not separator or key not in _KEYS or not value:
            words.append(word)
            continue

        if key == "path":
            path = value
        elif key == "tag":
            tags.extend(
                part.strip().lower()
                for part in value.split(",")
                if part.strip()
            )
        elif key == "after":
            after = value
        else:
            before = value

    unique_tags = tuple(dict.fromkeys(tags))
    return ParsedQuery(
        text=" ".join(words).strip(),
        filters=Filters(path=path, tags=unique_tags, after=after, before=before),
    )


def _key(word: str) -> str:
    return word.lower().strip(".,;:!?()[]{}\"'")


def expand(text: str, aliases: dict[str, tuple[str, ...]]) -> str:
    """Append canonical terms for known aliases, keeping the original words."""
    if not aliases:
        return text

    words = text.split()
    extra: list[str] = []
    for word in words:
        for canonical in aliases.get(_key(word), ()):
            if canonical not in extra:
                extra.append(canonical)
    return " ".join(words + extra) if extra else text


def variants(
    text: str, aliases: dict[str, tuple[str, ...]] | None = None
) -> list[str]:
    """One to three rule-based search variants, best first."""
    expanded = expand(text, aliases or {})
    out = [expanded]

    stripped = " ".join(
        word for word in expanded.split() if _key(word) not in STOPWORDS
    )
    if stripped and stripped.lower() != expanded.lower():
        out.append(stripped)

    return [variant for variant in out if variant.strip()][:3]
