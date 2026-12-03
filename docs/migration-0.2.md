# Migrating to 0.2

0.2 removes the compatibility aliases that kept the old `annotation*`
vocabulary alive. The data is unchanged: the vault is still markdown, the
settings file and CLI flags are the same, and the canonical routes are
`/api/highlights*`.

## Python

| Removed | Use instead |
|---|---|
| `api.annotate(...)` | `api.add_highlight(...)` |
| `api.list_annotations(conn, path)` | `api.list_highlights(conn, path)` |
| `api.remove_annotation(cfg, id)` | `api.remove_highlight(cfg, id)` |
| `api.reanchor_annotations(...)` | `api.reanchor_highlights(...)` |
| `sqlite.add_annotation(...)` | `highlights.add_highlight(...)` |
| `sqlite.annotations_for(...)` | `highlights.highlights_for(...)` |
| `sqlite.annotation(...)` | `highlights.highlight(...)` |
| `sqlite.all_annotations(...)` | `highlights.all_highlights(...)` |
| `sqlite.update_annotation_anchor(...)` | `highlights.update_highlight_anchor(...)` |
| `sqlite.delete_annotation(...)` | `highlights.delete_highlight(...)` |
| `sqlite.annotation_count(...)` | `highlights.highlight_count(...)` |
| `sqlite.chunk_for_annotation(...)` | `catalog.chunk_for_highlight(...)` |
| `sqlite.orphan_annotations(...)` | `highlights.orphan_highlights(...)` |

`from engram.store import sqlite` still exposes `sqlite.connect(...)` and
`sqlite.writing(...)`; table functions now live in their table module:

```python
from engram.store.sqlite import highlights

highlights.add_highlight(conn, path, quote, None, None, "", created)
```

## HTTP

| Removed | Use instead |
|---|---|
| `GET /api/annotations` | `GET /api/highlights` |
| `POST /api/annotations` | `POST /api/highlights` |
| `POST /api/annotations/delete` | `POST /api/highlights/delete` |

The request and response bodies are otherwise identical.

## JSON fields and types

| Removed | Use instead |
|---|---|
| `annotation_id` on review cards and review requests/responses | `highlight_id` |
| `AnnotationCreateRequest` | `HighlightCreateRequest` |
| `AnnotationDeleteRequest` | `HighlightDeleteRequest` |
| `AnnotationCreateResponse` | `HighlightCreateResponse` |
| `AnnotationDeleteResponse` | `HighlightDeleteResponse` |
| `AnnotationsResponse` | `HighlightsResponse` |

Clients written against v0.1.1 should read and send `highlight_id`. Both
fields carried the same integer; no data migration is needed.

## Python internals

`engram.api` no longer re-exports private helpers such as `_search`, `_SLUG`,
`_first_json` or `_take_model_call`. Import them from their owner modules
(`engram.application.retrieval.search`, `engram.core.text.slug`,
`engram.application.operations.feedback`, ...).

The `engram.interfaces.web.asgi.serve` wrapper is gone; import the runner from
`engram.interfaces.web.serve`.

## Not changed

- the markdown vault and front matter;
- the SQLite schema and migrations;
- CLI commands and their flags;
- settings keys and `settings.toml`;
- canonical `/api/highlights*` routes.
