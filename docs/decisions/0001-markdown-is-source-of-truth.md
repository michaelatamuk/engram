# 0001 — Markdown in a folder is the source of truth

**Status:** accepted

## Context

A personal knowledge base outlives any specific tool. Models change, vector
stores change, this application may be abandoned in a year.

## Decision

Knowledge lives as `.md` files in a user-owned folder, versioned with git.
The SQLite database is a cache: `engram reset` is always safe.

## Consequences

- The archive stays readable, greppable and portable without this code.
- Every schema or model change is a rebuild, never a migration.

## Amendment (2026-12-03) — derived versus durable tables

The "rebuild, never migrate" rule applies to **derived** data only. As the
product grew, the same database started holding things that are not derived:
events, revisions, highlights, proposals, query history.

- **Derived (droppable):** `files`, `chunks`, `chunks_fts`, `vectors`.
  `engram reset` wipes exactly these.
- **Durable (kept):** `meta`, `events`, `entities`, `mentions`, `links`,
  `revisions`, `highlights`, `reviews`, `queries`, `proposals`.
- Durable rows reference **paths and content hashes**, never chunk ids, so a
  rebuild cannot break them.
- Migrations are allowed for durable tables, applied forward-only, tracked in
  `meta.schema_version` (S0.14).

Rebuilding still never loses knowledge; it only loses the search index.
- Search quality depends on the corpus, not on the database.
