-- Character offsets for citation anchors (S8.6).

ALTER TABLE chunks ADD COLUMN start_off INTEGER;
ALTER TABLE chunks ADD COLUMN end_off INTEGER;
