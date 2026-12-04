-- Read-only public note links, keyed by the SHA-256 hash of the token.
CREATE TABLE IF NOT EXISTS share_links (
  id      TEXT PRIMARY KEY,
  path    TEXT NOT NULL,
  created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS share_links_path ON share_links(path);
