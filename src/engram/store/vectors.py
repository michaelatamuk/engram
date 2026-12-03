"""Vector math: float32 packing, cosine similarity and centroids."""

from __future__ import annotations

from array import array
from collections.abc import Sequence


def pack(vec: Sequence[float]) -> bytes:
    return array("f", vec).tobytes()


def unpack(blob: bytes) -> list[float]:
    values = array("f")
    values.frombytes(blob)
    return values.tolist()


def cosine(query: Sequence[float], matrix: Sequence[Sequence[float]]) -> list[float]:
    """Dot product against L2-normalised rows, i.e. cosine similarity."""
    if len(matrix) == 0:
        return []
    if len(matrix[0]) != len(query):
        raise ValueError(
            "embedding size mismatch: the index was built with another model. "
            "Run `engram ingest --reset`."
        )

    try:
        import numpy as np
    except ImportError:
        return [sum(a * b for a, b in zip(query, row, strict=True)) for row in matrix]

    q = np.asarray(query, dtype="float32")
    m = np.asarray(matrix, dtype="float32")
    return (m @ q).tolist()


def mean(rows: Sequence[Sequence[float]]) -> list[float]:
    """Centroid of several vectors, normalised."""
    if len(rows) == 0:
        return []

    try:
        import numpy as np

        values = np.asarray(rows, dtype="float32").mean(axis=0)
        centroid = [float(value) for value in values]
    except ImportError:
        length = len(rows)
        centroid = [
            sum(row[index] for row in rows) / length for index in range(len(rows[0]))
        ]

    norm = float((sum(value * value for value in centroid)) ** 0.5) or 1.0
    return [float(value) / norm for value in centroid]
