# Architecture

## Layers

| Layer | Package | Imports | Responsibility |
|---|---|---|---|
| core | `engram.core` | nothing from the project | chunking, ranking, prompt text |
| store | `engram.store` | stdlib | SQLite, vectors, schema, migrations |
| providers | `engram.providers` | `config`, `core.errors` | embeddings, chat, speech |
| application | `engram.application` | core, store, providers, config | settings, backup, export, reading, reviews |
| api | `engram.api` | application + all of the above | the remaining use cases and the facade |
| interfaces | `engram.interfaces` | `api`, `config` | CLI, web, MCP |

The rule is one-directional: `interfaces → api → application → {core, store,
providers}`. `core` knows nothing about SQL, HTTP or models. That is what makes
it testable without a database or a network.

`api.py` is a facade. New code should go into a focused `application/` module
and be re-exported from `api` only while old imports need it. The goal is that
`api.py` shrinks over time, not that it becomes the place for everything.

## Data flow

```text
vault/*.md
   │ parse            (parse/)
   ▼
 text ──► chunk ──► chunks ──► embed ──► float32 vectors
   │                                      │
   └────► FTS5 ───────────────────────────┤
                                          ▼
 query ──► embed ──► cosine ──┐       SQLite index
 query ──► tokens ──► BM25 ───┴─► RRF ──► hits ──► answer
```

`write_note` indexes only the file it wrote. A full `ingest` still walks the
whole vault: it reconciles deletions, renames and external edits. That split is
what keeps a save cheap on a large vault.

## Web transport

The HTTP surface is FastAPI on Uvicorn, mounted in `interfaces/web/`:

| Module | Responsibility |
|---|---|
| `asgi.py` | `create_app()` and the `serve()` compatibility entry point |
| `security.py` | auth, Host allowlist, Origin/CSRF, rate limits, body caps, security headers, probes |
| `static.py` | built UI, SPA fallback, attachments, vault export |
| `streaming.py` | NDJSON answers and the four-stream semaphore |
| `uploads.py` | multipart uploads, transcription proxy, shared pages |
| `routers/` | JSON endpoints grouped by surface: stats, notes, settings, reading, backups, jobs |
| `requests.py` / `schemas.py` | Pydantic request and response models; the OpenAPI contract |
| `serve.py` | the Uvicorn runner plus the watcher, digest and research loops |

JSON handlers return Pydantic models so `response_model` validates at runtime.
`Response` is reserved for files, redirects, errors and streaming. The old
dict-based `routes.py` and the `server.py` shim are gone; there is one HTTP
layer, not two.

## Where new code goes

| Change | Place |
|---|---|
| new CLI command | `interfaces/cli.py` |
| new file format | `parse/` + `parse/__init__.py` |
| new model provider | `providers/` |
| new table or query | `store/migrations/`, `store/sqlite.py` |
| new HTTP endpoint | `interfaces/web/routers/` + `requests.py` / `schemas.py` |
| HTTP security, limits or headers | `interfaces/web/security.py` |
| ranking or prompt change | `core/` |
| reading, review, settings, backup | `application/` |
| shared use case | `api.py` facade, then split when it grows |
| UI change | `web/src/` (`views/`, `components/`, `styles/`) |
| styles | one file per surface: `app.css`, `capture.css`, `settings.css`, `mobile.css`, `reading.css` |

## Deliberate omissions

No `utils.py`, no generic repository ceremony, no API versioning, no
dependency-injection framework. The application package exists where a real
boundary appeared; it is not a folder for its own sake. SQLite remains a
first-class store rather than an ORM abstraction, because the queries are the
product.
