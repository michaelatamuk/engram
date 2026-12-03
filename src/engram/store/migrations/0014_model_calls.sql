-- Model call audit (S13.14). Never stores prompt or note text.

CREATE TABLE IF NOT EXISTS model_calls (
  id        INTEGER PRIMARY KEY,
  ts        TEXT NOT NULL,
  model     TEXT NOT NULL,
  purpose   TEXT NOT NULL,
  prompt_hash TEXT NOT NULL,
  prompt_tokens INTEGER NOT NULL DEFAULT 0,
  completion_tokens INTEGER NOT NULL DEFAULT 0,
  latency_ms INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_model_calls_ts ON model_calls(ts);
