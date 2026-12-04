-- Per-agent MCP call budget, one row per agent and UTC day.
CREATE TABLE IF NOT EXISTS mcp_usage (
  agent TEXT NOT NULL,
  day   TEXT NOT NULL,
  calls INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(agent, day)
);
