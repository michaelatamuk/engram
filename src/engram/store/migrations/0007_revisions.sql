-- Revision snapshots (S5.4). Durable: keyed by path and content hash.

CREATE TABLE IF NOT EXISTS revisions (
  id      INTEGER PRIMARY KEY,
  path    TEXT NOT NULL,
  sha     TEXT NOT NULL,
  content TEXT NOT NULL,
  created TEXT NOT NULL,
  UNIQUE(path, sha)
);

CREATE INDEX IF NOT EXISTS idx_revisions_path ON revisions(path);
