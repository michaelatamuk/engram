-- Forgetting a curated memory leaves a durable tombstone.
CREATE TABLE IF NOT EXISTS memory_tombstones (
  id      INTEGER PRIMARY KEY,
  key     TEXT NOT NULL UNIQUE,
  path    TEXT NOT NULL,
  reason  TEXT NOT NULL DEFAULT '',
  created TEXT NOT NULL
);
