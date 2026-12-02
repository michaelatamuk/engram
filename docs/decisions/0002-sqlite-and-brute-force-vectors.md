# 0002 — SQLite with brute-force vectors instead of a vector database

**Status:** accepted

## Context

A personal vault is thousands of chunks, not millions. A vector database
adds a service to run, a backup to forget and a schema to migrate.

## Decision

Store vectors as float32 blobs in SQLite and score them in memory.

## Consequences

- Zero extra infrastructure; one file, one process, one deploy.
- Query cost grows linearly; the ceiling is roughly 50k chunks.
- Moving to pgvector or Qdrant later replaces `store/vectors.py` and one
  query, not the domain logic.
