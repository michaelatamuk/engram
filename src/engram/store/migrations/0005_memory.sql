-- Memory: events, entities and mentions (S4).
-- Durable tables: they reference paths, never chunk ids, so a rebuild of the
-- index cannot destroy them (ADR-0001).

CREATE TABLE IF NOT EXISTS events (
  id      INTEGER PRIMARY KEY,
  ts      TEXT NOT NULL,
  kind    TEXT NOT NULL,
  ref     TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_events_ref ON events(ref);
CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind);

CREATE TABLE IF NOT EXISTS entities (
  id       INTEGER PRIMARY KEY,
  name     TEXT NOT NULL UNIQUE,
  display  TEXT NOT NULL,
  kind     TEXT NOT NULL DEFAULT 'term',
  salience REAL NOT NULL DEFAULT 0,
  pinned   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS mentions (
  id        INTEGER PRIMARY KEY,
  entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  path      TEXT NOT NULL,
  snippet   TEXT NOT NULL DEFAULT '',
  created   TEXT,
  UNIQUE(entity_id, path)
);

CREATE INDEX IF NOT EXISTS idx_mentions_entity ON mentions(entity_id);
CREATE INDEX IF NOT EXISTS idx_mentions_path ON mentions(path);
