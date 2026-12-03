-- Wikilinks between notes (S5.1). Durable: keyed by path.

CREATE TABLE IF NOT EXISTS links (
  id     INTEGER PRIMARY KEY,
  src    TEXT NOT NULL,
  dst    TEXT NOT NULL,
  anchor TEXT,
  alias  TEXT,
  UNIQUE(src, dst, anchor)
);

CREATE INDEX IF NOT EXISTS idx_links_dst ON links(dst);
CREATE INDEX IF NOT EXISTS idx_links_src ON links(src);
