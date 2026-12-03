# application

The use-case layer. It coordinates pure `core` logic with `store`, `providers`
and `parse`. Interfaces (CLI, web, MCP) call these functions through the
`engram.api` facade; this package never imports `engram.api` or
`engram.interfaces`. `engram.api` is the only module outside this package that
imports it.

## Layout

```text
application/
  clock.py                 # now() for every stored timestamp
  content/                 # the vault, its notes and their metadata
    indexing/
      models.py            # model_key, ensure_model, floor_score, check_model
      vault.py             # EXCLUDED_PARTS, STARTER_NOTE, ensure_vault
      entities.py          # ENTITY_PROMPT, entity_names, salience, mentions, events
      highlights.py        # reanchor_highlights, index_highlight
      ingest.py            # INGEST_LOCK, ingest, index_file, _ingest
    notes/
      paths.py             # resolve_note
      write.py             # write_note, the single write path
      lifecycle.py         # delete, trash, undelete, history, restore, rename
      tags.py              # tags, set_tags
      bulk.py              # _remember_undo, bulk_notes, undo_bulk
      properties.py        # set_property
    properties/
      schema.py            # schema_path, property_schema, save/migrate schema
      values.py            # properties_of, parse_property_filters
      views.py             # note_list
  retrieval/               # finding and explaining
    search/
      budget.py            # _MODEL_STATE, start_model_query, take_model_call
      variants.py          # _search_variants
      hybrid.py            # search, _search: the pipeline orchestration
      stages.py            # VectorCache, cache, candidates, fusion, shaping
      literal.py           # matches: exhaustive literal search
    answers.py             # answer, answer_stream, prompt hints
    related.py             # related notes by content and shared entities
    evaluation.py          # retrieval questions, baselines and metric summaries
  library/                 # external material entering the vault
    reading/
      pages.py             # save_reading, reading_items, set_reading_status
      pdf.py               # pdf_file, pdf_pages
      highlights.py        # add/list/remove, highlight_all, promote, export
      reviews.py           # add_review, due_reviews, answer_review
      readwise.py          # import_readwise
    imports/
      folder.py            # import_tree, import_folder
      evernote.py          # import_evernote
      roam.py              # import_roam
    captures/
      capture.py           # _front_matter, add_capture, triage
      uploads.py           # safe_filename, _unique_note_path, upload_note,
                           # save_attachment, attachment_file
      audio.py             # import_audio_data, import_audio
      web.py               # capture_url
  knowledge/               # what the vault knows
    entities.py            # memory, entities, rebuild and evaluate extraction
    links.py               # backlinks, outgoing, broken links, neighbourhood
    graph.py               # the note graph
    timeline.py            # notes grouped by month
    digest/
      build.py             # DIGEST_DIR, digest and its supporting views
      render.py            # render_digest
      write.py             # write_digest
  curation/                # reviewing suggested changes
    proposals.py           # deterministic proposals and accept/reject
    contradictions.py      # judge, find and evaluate contradictions
  research/                # saved searches and their review notes
    saved.py               # add_saved_search, saved_searches, remove_saved_search
    run.py                 # run_research
  operations/              # process glue around the domains
    backup/
      archive.py           # backup, restore, BACKUP_VERSION
      export.py            # export_note, export_digest, export_vault_bytes
    settings/
      update.py            # describe/update/reset/export/import/impact/test
      health.py            # health, model_usage
    status.py              # stats, _reachable, readyz
    jobs.py                # background reindex jobs
    feedback.py            # feedback, answer verification, field extraction
    activity.py            # note_viewed view records
```

Every subpackage `__init__.py` re-exports the public names it had when the
module was flat, so `from engram.application.content.notes import write_note`
works and `engram.api` can import from the package. `clock.py` stays at the
top because every domain uses it.

## Dependency rules

`lint-imports` enforces these in `pyproject.toml`:

- `content` is foundational. Neither it nor `content.indexing` imports
  `retrieval`, `library`, `knowledge`, `curation`, `research` or `operations`.
- `retrieval` may import `content` (search needs `content.indexing.models`),
  but not `library`, `knowledge`, `curation`, `research` or `operations`.
- `library` may import `content` (reading, imports and captures all write
  notes), but not `retrieval`, `knowledge`, `curation`, `research` or
  `operations`. Within it, `imports` uses `captures`.
- `knowledge` may import `content` and `retrieval`, but not `curation`,
  `research` or `operations`.
- `curation` may import `content` (the note write/delete paths), but not
  `operations`.
- `research` may import `content`, `retrieval` and `curation`, but not
  `operations`.
- `operations` is the top-level glue and may import any of the domains.

Two edges reach slightly sideways, because the domains would otherwise have to
duplicate behavior. They are real, direct imports, not cycles:

- `knowledge.digest.build` imports `library.reading.reviews.due_reviews`: the
  digest reports reviews that are due. The contract for `knowledge` therefore
  forbids `curation`, `research` and `operations`, not `library`.
- `research.run` imports `curation.proposals._add`: a research note registers
  the same review proposal as any other suggestion. The contract for
  `research` therefore forbids only `operations`.

Inside a domain, import the concrete module (`from .paths import resolve_note`),
not a sibling package's `__init__`, to keep the graph explicit. The one lazy
edge is `content.notes.properties` importing `content.properties` inside the
function, which keeps notes and properties acyclic. The public facade stays in
`engram.api`: it re-exports every name that moved here so existing imports keep
working.
