# application

The use-case layer. It coordinates pure `core` logic with `store`, `providers`
and `parse`. Interfaces (CLI, web, MCP) call these functions through the
`engram.api` facade; this package never imports `engram.api` or
`engram.interfaces`.

## Layout

```text
application/
  clock.py          # now() for every stored timestamp
  index.py          # ingest, index_file, vault setup, model checks,
                    # entities, events, highlight indexing/reanchoring
  notes.py          # resolve/write/delete/restore, rename, tags,
                    # bulk edits and set_property
  properties.py     # property schema, migration, lookup and note listing
  search.py         # hybrid search, variants, model-call budget, floor checks
  digest.py         # daily digest, render_digest and write_digest
  backup.py         # backup and restore
  export.py         # export_note, export_digest, export_vault_bytes
  settings.py       # settings describe/update/reset/export/import/impact/test
  health.py         # health and model usage
  reading/
    pages.py        # save_reading, reading_items, set_reading_status
    pdf.py          # pdf_file, pdf_pages
    highlights.py   # highlight_all, highlight_to_note, export_highlight
    reviews.py      # add_review, due_reviews, answer_review
    readwise.py     # import_readwise
```

## Dependency rules

- `index.py` may use `core.text.properties` but not the write-side
  `notes.py` or `properties.py`.
- `notes.py` may use `index.py` and `core.text.slug`.
- `properties.py` may use `notes.write_note`.
- `search.py` uses `clock`, `store`, `providers` and `core`.
- `digest.py` uses `search._search`, `notes.write_note` and `clock`.
- `backup.py`, `export.py` and `reading/*` use these modules directly.

The public facade stays in `engram.api`: it re-exports every name that moved
here so existing imports keep working.
