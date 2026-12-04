-- Imported email messages, deduplicated by Message-ID.
CREATE TABLE IF NOT EXISTS email_seen (
  message_id TEXT PRIMARY KEY,
  path       TEXT NOT NULL,
  subject    TEXT NOT NULL DEFAULT '',
  received   TEXT NOT NULL DEFAULT ''
);
