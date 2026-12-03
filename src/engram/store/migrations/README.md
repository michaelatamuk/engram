# Migrations

The baseline schema is `../schema.sql` at version 1.

A change to a **durable** table (see ADR-0001) goes here as
`NNNN_short_name.sql`, where `NNNN` is the next integer.

Rules:

1. **Forward-only.** There are no down migrations; a mistake is fixed by the
   next file.
2. **Exactly once, with a checksum.** Files are applied in numeric order and
   recorded in `schema_migrations(version, checksum, applied_at)`, which also
   keeps `meta.schema_version` in sync. Never edit a file that has shipped; a
   changed checksum is refused at the next connect. Two files may not claim the
   same version.
3. **Safe on existing data.** Add columns with defaults, create tables, back
   fill in a separate statement if needed.
4. **Schema changes always need a migration.** `schema.sql` is the frozen v1
   baseline; editing it would leave existing indexes missing columns. Add a
   file instead, including for derived tables.
5. **One concern per file**, with a comment saying why the change exists.
