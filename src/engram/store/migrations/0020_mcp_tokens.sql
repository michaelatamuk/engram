-- Per-agent MCP tokens and their scopes.
CREATE TABLE IF NOT EXISTS mcp_tokens (
  id         INTEGER PRIMARY KEY,
  name       TEXT NOT NULL UNIQUE,
  token_hash TEXT NOT NULL UNIQUE,
  scopes     TEXT NOT NULL,
  created    TEXT NOT NULL,
  last_used  TEXT,
  revoked    INTEGER NOT NULL DEFAULT 0
);
