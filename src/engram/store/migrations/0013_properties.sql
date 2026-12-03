-- Typed front matter properties (S9.11). Durable: keyed by path and name.

CREATE TABLE IF NOT EXISTS properties (
  path  TEXT NOT NULL,
  name  TEXT NOT NULL,
  value TEXT NOT NULL,
  PRIMARY KEY(path, name, value)
);

CREATE INDEX IF NOT EXISTS idx_properties_name ON properties(name, value);
