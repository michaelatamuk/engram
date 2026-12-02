-- Derived index. Safe to drop and rebuild at any time.

PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
  id    INTEGER PRIMARY KEY,
  path  TEXT UNIQUE NOT NULL,
  mtime REAL NOT NULL,
  sha   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
  id      INTEGER PRIMARY KEY,
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  ord     INTEGER NOT NULL,
  heading TEXT NOT NULL DEFAULT '',
  text    TEXT NOT NULL,
  UNIQUE(file_id, ord)
);

CREATE INDEX IF NOT EXISTS idx_chunks_file ON chunks(file_id);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  text,
  heading,
  tokenize='unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS vectors (
  chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
  dim      INTEGER NOT NULL,
  data     BLOB NOT NULL
);
