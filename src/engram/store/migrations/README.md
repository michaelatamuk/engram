# Migrations

The baseline schema is `../schema.sql` at version 1.

A change to a **durable** table (see ADR-0001) goes here as
`NNNN_short_name.sql`, where `NNNN` is the next integer.

Rules:

1. **Forward-only.** There are no down migrations; a mistake is fixed by the
   next file.
2. **Exactly once.** Files are applied in numeric order and recorded in
   `meta.schema_version`. Never edit a file that has shipped.
3. **Safe on existing data.** Add columns with defaults, create tables, back
   fill in a separate statement if needed.
4. **Derived tables do not need migrations.** `files`, `chunks`, `chunks_fts`
   and `vectors` are recreated by `engram reset`; change `schema.sql` only.
5. **One concern per file**, with a comment saying why the change exists.
