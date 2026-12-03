-- 64-bit simhash for near-duplicate suppression at query time (S2.7).

ALTER TABLE chunks ADD COLUMN simhash INTEGER;
