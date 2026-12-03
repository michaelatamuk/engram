-- Capture dedupe (S3.3): content hash -> file path.

CREATE TABLE IF NOT EXISTS captures (
  content_sha TEXT PRIMARY KEY,
  path        TEXT NOT NULL,
  created     TEXT NOT NULL
);
