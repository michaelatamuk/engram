# parse

External input to text plus the metadata worth indexing.

```text
parse/
  __init__.py        # Document, read_document, SUPPORTED, suffix sets
  documents/         # local formats
    markdown.py
    html.py
    pdf.py
    frontmatter.py
    evernote.py      # ENEX exports
  sources/           # fetched input
    url.py           # SSRF checks, redirects, size cap, plain text
```

`parse` never writes into the vault. Code that copies files into the vault
lives in `engram.application.library.imports`; code that turns imported notes into
captures lives in the application layer.
