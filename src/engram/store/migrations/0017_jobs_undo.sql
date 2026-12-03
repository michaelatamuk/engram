-- Durable background jobs and bulk-action undo (restart-safe).

CREATE TABLE IF NOT EXISTS jobs (
  id       TEXT PRIMARY KEY,
  kind     TEXT NOT NULL,
  status   TEXT NOT NULL,
  counters TEXT,
  error    TEXT,
  created  TEXT NOT NULL,
  updated  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created);

CREATE TABLE IF NOT EXISTS undo_batches (
  token   TEXT PRIMARY KEY,
  created TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS undo_items (
  id       INTEGER PRIMARY KEY,
  token    TEXT NOT NULL REFERENCES undo_batches(token) ON DELETE CASCADE,
  ord      INTEGER NOT NULL,
  path     TEXT NOT NULL,
  content  TEXT NOT NULL,
  moved_to TEXT,
  trashed  TEXT
);

CREATE INDEX IF NOT EXISTS idx_undo_items_token ON undo_items(token);
