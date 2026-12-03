-- Proposal queue (S5.10, ADR-0010). Nothing here changes the vault by itself.

CREATE TABLE IF NOT EXISTS proposals (
  id        INTEGER PRIMARY KEY,
  signature TEXT NOT NULL UNIQUE,
  kind      TEXT NOT NULL,
  payload   TEXT NOT NULL,
  evidence  TEXT NOT NULL DEFAULT '[]',
  model     TEXT NOT NULL DEFAULT '',
  created   TEXT NOT NULL,
  status    TEXT NOT NULL DEFAULT 'pending'
);

CREATE INDEX IF NOT EXISTS idx_proposals_status ON proposals(status);
