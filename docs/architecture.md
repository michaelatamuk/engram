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

### Import contracts

`lint-imports` (configured in `pyproject.toml`) enforces the boundaries that
hold today:

- `core` imports nothing else from `engram`.
- `store` does not import `providers`, `application`, `api`, `parse` or
  `interfaces`.
- `providers` does not import `application`, `api` or `interfaces`.
- `application` and `api` do not import `interfaces`.

`interfaces` may import every lower layer, and `parse`, `config`, `log` and
`settings_registry` are cross-cutting helpers that lower layers may use.

One direction is deliberately not asserted yet: `application/backup.py` and
`application/reading.py` lazily import `..api` for `resolve_note`, `ingest`,
`digest`, `render_digest`, `_slug` and `write_note`. Those functions still live
in the facade, so application sits above the facade in the import graph even
though the architectural intent is the opposite. A `layers` contract would fail
on that cycle today. The exception is limited to those two modules and the
names above; it should disappear when the remaining use cases move out of
`api.py`. Do not add the reverse rule (`application` must not import `api`)
until that extraction is done.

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

### Runtime model

The web process is intentionally single-worker. CSRF tokens, rate-limit
buckets, the answer-stream semaphore and the watcher/digest/research loops are
process-local; `create_app()` refuses `WEB_CONCURRENCY > 1` instead of silently
multiplying them. `serve()` also passes `workers=1` to Uvicorn.

Blocking work does not run on the event loop. JSON and file handlers are plain
`def` functions, so Starlette executes them in its threadpool; multipart work
and model calls use `run_in_threadpool`; the NDJSON answer path already bridges
a synchronous generator with `iterate_in_threadpool`. Only body parsing and
streaming remain `async`.

`BodyLimitMiddleware` sits inside the auth/CSRF guard and drains the request
body while counting real bytes. A declared `Content-Length` is a fast path, but
a chunked body without a length is still capped, and non-identity
`Content-Encoding` is rejected. The limit is 2 MB for JSON and 64 MB for the
three multipart paths.

## Where new code goes

| Change | Place |
|---|---|
| new CLI command | `interfaces/cli.py` |
| new file format | `parse/` + `parse/__init__.py` |
| new model provider | `providers/` |
| new table or query | `store/migrations/`, `store/sqlite.py` |
| new HTTP endpoint | `interfaces/web/routers/` + `requests.py` / `schemas.py` |
| HTTP security, limits or headers | `interfaces/web/security.py` |
| markdown text, chunking, links, tasks | `core/text/` |
| query, ranking, metrics, near-duplicates | `core/retrieval/` |
| prompt or context construction | `core/prompting/` |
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
