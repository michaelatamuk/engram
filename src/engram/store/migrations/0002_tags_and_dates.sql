-- Tags and creation dates for filters (S2.0).

ALTER TABLE files ADD COLUMN created TEXT;

CREATE TABLE IF NOT EXISTS tags (
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  tag     TEXT NOT NULL,
  PRIMARY KEY (file_id, tag)
);

CREATE INDEX IF NOT EXISTS idx_tags_tag ON tags(tag);
