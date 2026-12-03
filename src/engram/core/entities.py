"""Deterministic entity extraction.

Single capitalised words are too noisy (every sentence starts with one), so
we take multi-word capitalised phrases, front matter tags, and alias keys.
The model-based extractor lives in `api` and is opt-in.
"""

from __future__ import annotations

import re

_PHRASE = re.compile(r"\b([A-Z][\w-]{2,}(?:[ \t]+[A-Z][\w-]{2,}){0,2})\b")
_SENTENCE_START = {
    "the", "this", "that", "these", "those", "we", "our", "it", "if", "when",
    "after", "before", "every", "each", "a", "an", "in", "on", "at", "for",
    "but", "and", "or", "so", "then", "there", "they", "he", "she",
}


def extract(
    text: str,
    tags: tuple[str, ...] = (),
    aliases: dict[str, tuple[str, ...]] | None = None,
) -> list[str]:
    """Return lowercase entity names, deduplicated and stable."""
    names: set[str] = {tag.lower() for tag in tags if tag}

    for match in _PHRASE.finditer(text):
        phrase = " ".join(match.group(1).split())
        words = phrase.split()
        while words and words[0].lower() in _SENTENCE_START:
            words.pop(0)
        if len(words) < 2:
            continue
        names.add(" ".join(words).lower())

    if aliases:
        lowered = text.lower()
        for key in aliases:
            if key and key in lowered:
                names.add(key)

    return sorted(names)
