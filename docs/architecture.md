# Architecture

## Layers

| Layer | Package | Imports | Responsibility |
|---|---|---|---|
| core | `engram.core` | nothing from the project | chunking, ranking, prompt text |
| store | `engram.store` | stdlib | SQLite, vectors, schema |
| providers | `engram.providers` | `config` | embeddings, chat models |
| api | `engram.api` | all of the above | the use cases |
| interfaces | `engram.interfaces` | `api`, `config` | CLI, web, MCP |

The rule is one-directional: `interfaces → api → {core, store, providers}`.
`core` knows nothing about SQL, HTTP or models. That is what makes it
testable without a database or a network.

## Why `api.py` exists

Someone has to wire the three I/O-free pieces together, and that wiring is
not itself a domain rule. `api.py` is one module, not a layer: it holds
`ingest`, `search`, `answer`, `stats`. Interfaces call it and nothing else,
so every client shares exactly one implementation of each use case.

## Data flow

```
vault/*.md
   │  parse            (parse/)
   ▼
text ── chunk ──► chunks ── embed ──► float32 vectors
   │                                     │
   └──── FTS5 ───────────────────────────┤
                                         ▼
query ── embed ──► cosine ─┐         SQLite index
                           ├─ RRF ──► hits ──► answer
query ── tokens ─► BM25 ───┘
```

## Where new code goes

| Change | Place |
|---|---|
| new CLI command | `interfaces/cli.py` |
| new file format | `parse/` + `parse/__init__.py` |
| new model provider | `providers/` |
| new table or query | `store/schema.sql`, `store/sqlite.py` |
| ranking change | `core/search.py` |
| prompt change | `core/answer.py` |
| UI change | `web/src/` (`views/`, `components/`, `styles/`) |

## Deliberate omissions

No `utils.py`, no repository/service ceremony, no API versioning, no
dependency-injection framework. At this size they add folders, not
boundaries.
