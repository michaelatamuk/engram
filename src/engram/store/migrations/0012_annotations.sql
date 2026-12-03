-- Annotations on a note (S9.5). Durable: keyed by path, never chunk ids.

CREATE TABLE IF NOT EXISTS annotations (
  id        INTEGER PRIMARY KEY,
  path      TEXT NOT NULL,
  quote     TEXT NOT NULL,
  start_off INTEGER,
  end_off   INTEGER,
  comment   TEXT NOT NULL DEFAULT '',
  created   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_annotations_path ON annotations(path);
