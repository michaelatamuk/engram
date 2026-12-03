-- Query log, note views and saved searches (S6).

CREATE TABLE IF NOT EXISTS queries (
  id             INTEGER PRIMARY KEY,
  ts             TEXT NOT NULL,
  text           TEXT NOT NULL,
  kind           TEXT NOT NULL DEFAULT 'search',
  result_count   INTEGER NOT NULL DEFAULT 0,
  clicked_path   TEXT
);

CREATE INDEX IF NOT EXISTS idx_queries_ts ON queries(ts);

CREATE TABLE IF NOT EXISTS note_views (
  path  TEXT PRIMARY KEY,
  ts    TEXT NOT NULL,
  count INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS saved_searches (
  id       INTEGER PRIMARY KEY,
  name     TEXT NOT NULL UNIQUE,
  query    TEXT NOT NULL,
  created  TEXT NOT NULL,
  last_run TEXT
);
