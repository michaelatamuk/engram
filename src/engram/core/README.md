# core

Pure domain logic: no database, no network, no filesystem. Import contracts in
`pyproject.toml` keep the domains independent.

```text
core/
  __init__.py        # re-exports the public modules; callers may use this
  errors.py          # shared exception taxonomy
  text/              # markdown as text
    chunk.py
    entities.py
    links.py
    properties.py     # reserved keys, flat values, typed coercion
    slug.py           # filename-safe slugs
    tasks.py
  retrieval/         # query -> ranked ids
    query.py         # filters, variants, FTS quoting
    ranking.py       # RRF and top-k ordering
    simhash.py       # near-duplicate detection
    metrics.py       # recall, MRR, nDCG
  prompting/         # context -> prompt
    prompt.py
```

## Rules

- A module belongs to a domain, not to a layer.
- A domain becomes a subpackage at its third module; before that the cost of a
  folder is higher than the cost of a flat file.
- No `utils.py`, `common.py` or `helpers.py`. If a helper has no owner, the
  domain boundary is wrong.
- `text` does not import `retrieval` or `prompting`; `retrieval` does not
  import `prompting`; `prompting` does not import the other two. The contracts
  in `pyproject.toml` enforce this.
- New callers should import from the domain module (`engram.core.text.chunk`)
  or from the re-export (`from engram.core import chunk`). Internal moves stay
  behind `core/__init__.py`.
