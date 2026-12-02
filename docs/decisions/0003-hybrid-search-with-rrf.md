# 0003 — Hybrid retrieval fused with reciprocal rank fusion

**Status:** accepted

## Context

Vectors miss exact identifiers and code. BM25 misses paraphrase. Blending
raw scores requires calibration that breaks whenever a model changes.

## Decision

Run both retrievers, then fuse rankings with RRF (`1 / (60 + rank)`).

## Consequences

- No score normalisation, no per-model tuning.
- An item found by both retrievers reliably outranks one found by either.
- Fusion is a pure function, so it is covered by unit tests without a
  database.
