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
- Search quality depends on the corpus, not on the database.
