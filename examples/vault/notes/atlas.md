# Atlas Search

Atlas Search replaced the old index in the project. The decision was to keep
the markdown vault as the source of truth and rebuild the SQLite index when the
embedding model changes.

## Why it matters

The index is disposable. Deleting `data/index.db` and running `engram ingest`
must restore search without touching a single note.

## Links

- [[projects/engram]]
