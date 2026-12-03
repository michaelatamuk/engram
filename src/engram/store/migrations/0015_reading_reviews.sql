-- Reading highlights, review schedule and per-day digest memory (S14).

ALTER TABLE annotations ADD COLUMN color TEXT NOT NULL DEFAULT 'amber';
ALTER TABLE annotations ADD COLUMN orphaned INTEGER NOT NULL DEFAULT 0;
ALTER TABLE annotations ADD COLUMN page INTEGER;
ALTER TABLE annotations ADD COLUMN rects TEXT;

ALTER TABLE chunks ADD COLUMN annotation_id INTEGER;

CREATE TABLE IF NOT EXISTS reviews (
  id            INTEGER PRIMARY KEY,
  annotation_id INTEGER NOT NULL UNIQUE,
  due           TEXT NOT NULL,
  interval      INTEGER NOT NULL DEFAULT 1,
  streak        INTEGER NOT NULL DEFAULT 0,
  last_result   TEXT,
  created       TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reviews_due ON reviews(due);

CREATE TABLE IF NOT EXISTS digest_seen (
  day  TEXT NOT NULL,
  item TEXT NOT NULL,
  PRIMARY KEY(day, item)
);
