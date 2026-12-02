# Changelog

## Unreleased

- `engram ingest` reconciles the index with the vault: deleted, emptied and
  renamed notes no longer stay searchable (S2.1).

## 0.1.0 — 2026-12-03

- markdown vault as the source of truth; SQLite index is disposable
- FTS5 + float32 vectors, fused with reciprocal rank fusion
- cited answers over any OpenAI-compatible endpoint
- CLI: `ingest`, `find`, `ask`, `stats`, `reset`, `serve`, `mcp`
- stdlib web UI with optional HTTP Basic auth
- Docker image and Render blueprint
