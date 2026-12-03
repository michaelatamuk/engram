# application

The use-case layer. It coordinates pure `core` logic with `store`, `providers`
and `parse`. Interfaces (CLI, web, MCP) call these functions through the
`engram.api` facade; this package never imports `engram.api` or
`engram.interfaces`.

## Layout

```text
application/
  clock.py            # now() for every stored timestamp
  answers.py          # answer, answer_stream and the answer prompt hints
  status.py           # stats and the readiness probes
  entities.py         # memory, entities, rebuild and evaluate entity extraction
  captures.py         # text, upload, attachment, URL and audio capture
  links.py            # backlinks, outgoing, broken links and neighbourhood
  proposals.py        # deterministic proposals and accept/reject
  contradictions.py   # judge, find and evaluate contradictory mentions
  related.py          # related notes by content and shared entities
  research.py         # saved searches and the notes they produce
  jobs.py             # background reindex jobs
  feedback.py         # feedback, answer verification and field extraction
  timeline.py         # notes grouped by month
  graph.py            # the note graph
  activity.py         # note_viewed view records
  indexing/
    models.py         # model_key, ensure_model, floor_score, check_model
    vault.py          # EXCLUDED_PARTS, STARTER_NOTE, ensure_vault
    entities.py       # ENTITY_PROMPT, entity_names, salience, mentions, events
    highlights.py     # reanchor_highlights, index_highlight
    ingest.py         # INGEST_LOCK, ingest, index_file, _ingest
  notes/
    paths.py          # resolve_note
    write.py          # write_note, the single write path
    lifecycle.py      # delete, trash, undelete, history, restore, rename
    tags.py           # tags, set_tags
    bulk.py           # _remember_undo, bulk_notes, undo_bulk
    properties.py     # set_property
  properties/
    schema.py         # schema_path, property_schema, save/migrate schema
    values.py         # properties_of, parse_property_filters
    views.py          # note_list
  search/
    budget.py         # _MODEL_STATE, start_model_query, take_model_call
    variants.py       # _search_variants
    hybrid.py         # VectorCache, _search, search, matches
  digest/
    build.py          # DIGEST_DIR, digest and its supporting views
    render.py         # render_digest
    write.py          # write_digest
  backup/
    archive.py        # backup, restore, BACKUP_VERSION
    export.py         # export_note, export_digest, export_vault_bytes
  settings/
    update.py         # describe/update/reset/export/import/impact/test
    health.py         # health, model_usage
  reading/
    pages.py          # save_reading, reading_items, set_reading_status
    pdf.py            # pdf_file, pdf_pages
    highlights.py     # add/list/remove, highlight_all, promote, export
    reviews.py        # add_review, due_reviews, answer_review
    readwise.py       # import_readwise
  imports/
    folder.py         # import_tree, import_folder
    evernote.py       # import_evernote
```

Every subpackage `__init__.py` re-exports the names that used to live in the
old flat module, so `from engram.application.notes import write_note` keeps
working, and `engram.api` can import from the package.

## Dependency rules

- `indexing` is the bottom of this layer: ingest and the search-side records
  never import `notes`, `properties`, `search`, `digest`, `backup`, `settings`
  or `reading`.
- `notes.paths` is standalone. `notes.write` uses paths plus
  `indexing.ingest`. `notes.lifecycle` uses paths plus `indexing.ingest`.
  `notes.tags` uses the write path; `notes.bulk` uses paths, write, tags and
  lifecycle; `notes.properties` uses write and the `properties` package.
- `properties.schema` uses `notes.write` and `notes.paths`;
  `properties.values` and `properties.views` read the store and the schema.
  `notes.properties` imports the properties package lazily, so the two
  packages do not form an import cycle.
- `search.hybrid` uses budget, variants and `indexing.models`; `variants` uses
  budget only.
- `digest.build` uses `search.hybrid`, `reading.reviews` and the clock;
  `digest.write` uses `notes.write` and the renderer.
- `backup.archive` uses `notes.paths` and `indexing.ingest`;
  `backup.export` uses `notes.paths` and `digest.build`/`render`.
- `settings.update` and `settings.health` are independent of the other
  domains.
- `reading.pages` uses `notes.write`/`paths` and `notes.properties`;
  `reading.highlights` uses `notes.write`/`paths` and
  `indexing.highlights`; `reading.readwise` uses `notes.write`/`paths` and
  `indexing.highlights`; `reading.pdf` uses `notes.paths`.
- `answers` uses `search.hybrid` and the search budget; `related` uses the
  vector cache in `search.hybrid`.
- `captures` uses `notes.write` and `indexing.ingest`; `imports.folder` and
  `imports.evernote` build on `captures` and `indexing`.
- `links` reads the link index in the store; `graph` uses `links._link_index`.
- `proposals` uses the note write/delete paths and the core chunk/simhash
  helpers; `research` uses `proposals`, `search` and `notes.write`.
- `entities`, `status`, `timeline`, `activity`, `jobs`, `feedback` and
  `contradictions` read or write the store directly and use only the
  `indexing`, provider and notes helpers they need.

Inside the package, import the concrete module
(`from .paths import resolve_note`), not a sibling package's `__init__`, to
keep the dependency graph explicit and free of cycles. The public facade stays
in `engram.api`: it re-exports every name that moved here so existing imports
keep working.
