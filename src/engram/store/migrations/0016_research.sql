-- Scheduled research for saved searches (S6.12).

ALTER TABLE saved_searches ADD COLUMN frequency TEXT NOT NULL DEFAULT 'off';
ALTER TABLE saved_searches ADD COLUMN last_research TEXT;

CREATE TABLE IF NOT EXISTS research_seen (
  query TEXT NOT NULL,
  path  TEXT NOT NULL,
  seen  TEXT NOT NULL,
  PRIMARY KEY(query, path)
);
