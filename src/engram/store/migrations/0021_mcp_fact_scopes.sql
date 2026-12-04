-- Each agent token can read/propose only its allowed fact scopes.
ALTER TABLE mcp_tokens ADD COLUMN fact_scopes TEXT NOT NULL DEFAULT 'user';
