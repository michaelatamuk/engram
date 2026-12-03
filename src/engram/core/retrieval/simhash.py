"""Near-duplicate detection with a 64-bit simhash.

Two chunks whose fingerprints differ by a few bits are almost the same text.
Suppression happens at query time only: the index keeps every chunk, so a
duplicate is never lost, just not repeated in one result list.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence

_WORD = re.compile(r"\w+", re.UNICODE)
BITS = 64
MASK = (1 << BITS) - 1


def to_signed(value: int) -> int:
    """SQLite INTEGER is signed 64-bit; store the same bit pattern."""
    return value - (1 << BITS) if value > (MASK >> 1) else value


def simhash(text: str) -> int:
    weights = [0] * BITS
    for token in _WORD.findall(text.lower()):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "little")
        for bit in range(BITS):
            weights[bit] += 1 if (value >> bit) & 1 else -1

    fingerprint = 0
    for bit, weight in enumerate(weights):
        if weight >= 0:
            fingerprint |= 1 << bit
    return fingerprint


def hamming(left: int, right: int) -> int:
    """Distance between two fingerprints, signed or unsigned."""
    return ((left ^ right) & MASK).bit_count()


def dedupe(items: Sequence[dict], distance: int = 3) -> list[dict]:
    """Keep the first of any group of near-identical items, in rank order."""
    kept: list[tuple[dict, int | None]] = []
    for item in items:
        value = item.get("simhash")
        if value is None:
            kept.append((item, None))
            continue
        if all(
            other is None or hamming(value, other) > distance
            for _, other in kept
        ):
            kept.append((item, value))
    return [item for item, _ in kept]
