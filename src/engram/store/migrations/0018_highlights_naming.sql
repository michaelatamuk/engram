-- Unify the stored vocabulary with the product vocabulary. The table has
-- always held highlights: the UI, most of the HTTP API and ADR-0001 already
-- call them highlights, while the schema and a few older routes said
-- "annotation". Rename the durable table and every foreign-looking column in
-- place so existing databases keep their rows and ids.

ALTER TABLE annotations RENAME TO highlights;

DROP INDEX IF EXISTS idx_annotations_path;
CREATE INDEX IF NOT EXISTS idx_highlights_path ON highlights(path);

ALTER TABLE reviews RENAME COLUMN annotation_id TO highlight_id;
ALTER TABLE chunks RENAME COLUMN annotation_id TO highlight_id;
