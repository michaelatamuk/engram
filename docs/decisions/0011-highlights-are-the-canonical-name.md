# 0011 — Highlights are the canonical name

## Context

The UI has always called a saved passage and its comment a **highlight**.
The first durable table, several Python functions and a few HTTP routes were
introduced as **annotations** instead. That split leaks into SQL, API types,
reviews and tests, and it makes "annotation" look like a second concept when it
is the same stored row.

`v0.1.1` is released and its built UI calls `/api/annotations`,
`/api/annotations/delete` and sends `annotation_id` when scheduling a review.
Those clients must keep working.

## Decision

1. **Storage is `highlights`.** Migration `0018_highlights_naming.sql` renames
   the table `annotations` to `highlights`, `reviews.annotation_id` to
   `highlight_id`, and `chunks.annotation_id` to `highlight_id`. Ids and rows
   are preserved in place.
2. **Python code says highlight.** `add_highlight`, `list_highlights`,
   `remove_highlight`, `highlights_for`, `all_highlights`, `highlight_count`,
   `chunk_for_highlight` and `orphan_highlights` are canonical. Thin aliases
   (`annotate`, `list_annotations`, `remove_annotation`, and the store-level
   `*_annotation` spellings) remain for imports that have not moved yet.
3. **HTTP is `/api/highlights`.**
   - `GET /api/highlights` returns every highlight, optionally filtered by `q`.
   - `GET /api/highlights?path=...` returns only the highlights anchored in
     that note. This is one route with two modes, not a second global shape.
   - `POST /api/highlights` creates one; `POST /api/highlights/delete` removes
     one.
   - `GET/POST /api/annotations` and `POST /api/annotations/delete` are
     deprecated aliases that delegate to exactly the same handlers.
4. **Reviews speak `highlight_id`.** Request bodies accept `highlight_id`, and
   still accept `annotation_id` as a deprecated field. Responses include
   `highlight_id` and keep `annotation_id` as a deprecated JSON alias so the
   released UI continues to read it. `ReviewCard` follows the same rule.
5. **CSS and e2e selectors stay put.** Classes such as `.annotation-bar` and
   `.annotations` describe layout, not the domain model, so renaming them would
   break styling and Playwright selectors without improving the API.

## Consequences

- A fresh database creates the old tables in migrations `0012` and `0015` and
  then renames them in `0018`; an existing `v0.1.1` database runs only `0018`.
- New code has one word for the concept. The remaining `$annotation` names are
  explicit compatibility aliases, not competing vocabulary.
- Removing the aliases is a future breaking change and needs a deprecation
  window plus a new API version or route removal note.

## 0.2 update

The deprecation window is over, so the compatibility layer described in
points 2–4 above is removed:

- The Python aliases `annotate`, `list_annotations`, `remove_annotation` and
  `reanchor_annotations`, and the store-level `*_annotation` aliases, no longer
  exist. The canonical highlight names are the only spellings.
- `GET/POST /api/annotations` and `POST /api/annotations/delete` now return
  404. Only `/api/highlights`, `/api/highlights/delete` and the other
  `/api/highlights*` routes remain.
- Review requests accept `highlight_id` only, and review responses contain
  `highlight_id` only; the `annotation_id` alias is gone.
- CSS class names such as `.annotation-bar` and `.annotations` still describe
  layout and stay unchanged.
