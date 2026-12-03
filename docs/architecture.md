# Architecture

## Layers

| Layer | Package | Imports | Responsibility |
|---|---|---|---|
| core | `engram.core` | nothing from the project | chunking, ranking, prompt text |
| store | `engram.store` | stdlib | SQLite, vectors, schema, migrations |
| providers | `engram.providers` | `config`, `core.errors` | embeddings, chat, speech |
| application | `engram.application` | core, store, providers, config | every use case, grouped by domain |
| api | `engram.api` | application + all of the above | the public facade |
| interfaces | `engram.interfaces` | `api`, `config` | CLI, web, MCP |

The rule is one-directional: `interfaces → api → application → {core, store,
providers}`. `core` knows nothing about SQL, HTTP or models. That is what makes
it testable without a database or a network.

`api.py` is a facade. New code should go into a focused `application/` module
and be re-exported from `api` only while old imports need it. The goal is that
`api.py` shrinks over time, not that it becomes the place for everything.

### Import contracts

`lint-imports` (configured in `pyproject.toml`) enforces the boundaries:

- `core` imports nothing else from `engram`.
- `store` does not import `providers`, `application`, `api`, `parse` or
  `interfaces`.
- `providers` does not import `application`, `api` or `interfaces`.
- `application` does not import `api` or `interfaces`.
- `api` does not import `interfaces`.

`interfaces` may import every lower layer, and `parse`, `config`, `log` and
`settings_registry` are cross-cutting helpers that lower layers may use.

`settings_registry/` is a package split by the surface each setting belongs to:
`types.py` holds `Setting` and `SettingError`; `registry.py` aggregates the
group tuples, owns the lookups (`BY_KEY`, `SECRET_KEYS`, `RESTART_FIELDS`) and
all file/environment behavior (`resolve`, `dump`, `parse_document`, `write`,
`remove`, `backup`, `describe`); `groups/` keeps one module per Settings UI
group plus `meaning.py` for "How meaning is compared". `registry.py`
concatenates the groups in `GROUPS` order, so the Settings page keeps its
stable order. The package `__init__.py` re-exports every public name of the old
flat module, so `from engram import settings_registry as settings` and
`from engram.settings_registry import SETTINGS` are unchanged. The map and the
rule for adding a group live in `settings_registry/README.md`.

`interfaces/` is split by surface, not by layer. `cli/` keeps `app.py` (the
entry point and connection factory), `parser.py` (all argparse wiring) and
`commands/` (index, notes, reading, settings, integrations). The
`telegram/`, `watcher/` and `doctor/` packages each keep their transport or
loop separate from their glue, and `web/security/` splits HTTP policy into
configuration, network checks, headers, body limits, the guard middleware and
the probes. Every package `__init__.py` re-exports the names of the old flat
module, so `engram.interfaces.cli:main`, `from engram.interfaces import
watcher` and `from .security import cfg_of, fail, secure` keep working.
`interfaces/README.md` records the full tree.

`application/` owns the use cases and is split by domain: `indexing/`,
`notes/`, `properties/`, `search/`, `digest/`, `backup/`, `settings/`,
`reading/` and `imports/`, with `clock.py` shared by all of them. The
cross-domain use cases live next to them as focused modules: `answers.py`,
`status.py`, `entities.py`, `captures.py`, `links.py`, `proposals.py`,
`contradictions.py`, `related.py`, `research.py`, `jobs.py`, `feedback.py`,
`timeline.py`, `graph.py` and `activity.py`. Files inside a domain are
named by responsibility (`paths.py`, `write.py`, `lifecycle.py`,
`hybrid.py`, `archive.py`, `health.py`, ...). Each domain's `__init__.py`
re-exports its names, so the old flat import paths keep working. `api.py` is
only a facade that re-exports those functions, so `interfaces` continues to
depend on a single module.

Dependencies point one way: `indexing` uses only store-level and provider
helpers; `notes` builds on `indexing`; `properties` builds on `notes`;
`search` builds on `indexing`; `digest` and `backup` build on search, reading
and notes; `reading` builds on notes and indexing. The cross-domain modules
build on those packages: `answers` and `related` on `search`, `captures` on
`notes` and `indexing`, `imports` on `captures`, `graph` on `links`,
`proposals` on the note write paths, and `research` on `proposals` and
`search`. Inside a domain, modules import concrete siblings rather than the
package `__init__`. The one lazy edge is `notes.properties` importing the
`properties` package; that keeps the notes/properties pair acyclic. New code
belongs in the domain that owns the use case and is re-exported from `api`
only while callers still need that path. `application/README.md` records the
full tree and rules.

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
| `security/` | HTTP policy split into `config`, `net`, `headers`, `limits`, `guard` and `probes`; `__init__` re-exports the old flat names |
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

`security/` keeps `__init__.py` as a facade: `config.py` owns `cfg_of`,
`settings_mtime` and `reload_cfg`; `net.py` owns Host/Origin checks, client
identity and the rate-limit state; `headers.py` owns CSP and the JSON error
shape; `limits.py` owns the body caps and `BodyLimitMiddleware`; `guard.py`
owns the single-worker check, `install`, the auth/CSRF middleware and the
exception handlers; `probes.py` owns the `healthz`/`readyz`/`csrf` router.
`asgi.py` and the rest of the web layer keep importing the public names from
`security`, so the split is invisible to them and to the OpenAPI schema.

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
| new CLI command | `interfaces/cli/commands/` and wire it in `parser.py` |
| new file format | `parse/documents/` + `parse/__init__.py` |
| new model provider | `providers/<capability>/` |
| new table or query | `store/migrations/`, `store/sqlite/<domain>.py` |
| new HTTP endpoint | `interfaces/web/routers/` + `requests.py` / `schemas.py` |
| HTTP security, limits or headers | `interfaces/web/security/` (`guard.py`, `limits.py`, `headers.py`, ...) |
| markdown text, chunking, links, tasks | `core/text/` |
| query, ranking, metrics, near-duplicates | `core/retrieval/` |
| prompt or context construction | `core/prompting/` |
| use case (index, notes, search, digest, backup, settings, reading, capture, graph, research, ...) | `application/<module or domain>/` |
| a name older callers still import from `api` | re-export it from `application/`, then from `api.py` |
| UI change | `web/src/` (`views/`, `hooks/`, `api/endpoints/`, `components/`, `styles/`) |
| styles | one file per surface: `app.css`, `capture.css`, `settings.css`, `mobile.css`, `reading.css` |

## Deliberate omissions

No `utils.py`, no generic repository ceremony, no API versioning, no
dependency-injection framework. The application package exists where a real
boundary appeared; it is not a folder for its own sake. SQLite remains a
first-class store rather than an ORM abstraction, because the queries are the
product.
