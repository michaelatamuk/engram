-- Answer feedback (S8.15). Durable: used to seed real questions.

CREATE TABLE IF NOT EXISTS feedback (
  id       INTEGER PRIMARY KEY,
  ts       TEXT NOT NULL,
  question TEXT NOT NULL,
  useful   INTEGER NOT NULL,
  sources  TEXT NOT NULL DEFAULT '[]'
);
