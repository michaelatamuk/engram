"""Query text plus structured filters.

`tag:ops after:2026-01-01 backup restore` splits into filters and free text.
Unknown `key:value` pairs stay in the text so a colon in a sentence is safe.
"""

from __future__ import annotations

from dataclasses import dataclass

_KEYS = {"path", "tag", "after", "before"}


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
