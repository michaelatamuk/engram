# store

SQLite persistence. `from engram.store import sqlite` gives the connection
lifecycle (`sqlite.connect`, `sqlite.writing`); callers import the table module
they use, for example `from engram.store.sqlite import catalog`, rather than
going through a package `__init__` facade.

```text
store/
  vectors.py          # pack/unpack/cosine, not SQL
  schema.sql          # baseline schema
  migrations/         # forward-only SQL files
  sqlite/
    connection.py     # connection, writer lock, transaction helper
    migrations/       # baseline, registry, checksums, apply
    clock.py          # utc_now()
    locks.py          # process-wide writer lock
    meta.py           # meta, reset, counts
    catalog.py        # files, chunks, vectors, FTS
    memory.py         # events, entities, mentions, salience
    notes.py          # links, revisions, properties
    highlights.py     # highlight CRUD
    reviews.py        # reviews and digest memory
    captures.py       # capture dedupe
    proposals.py      # merge/link proposals
    insights/
      queries.py      # logged queries, events, note views
      saved.py        # saved searches and research schedule
      feedback.py     # answer feedback
      usage.py        # model-call audit and usage totals
    jobs.py           # reindex jobs and bulk-undo batches
```

`schema.sql` and `migrations/` stay at the store root: they are data, not
Python modules. `connection.py` applies the baseline and migrations; every
other module owns one table/domain.
