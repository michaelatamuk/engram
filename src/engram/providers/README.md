# providers

External model and service adapters. Nothing here imports `application`, `api`
or `interfaces`.

```text
providers/
  usage.py          # _record: one audit row per model call, no prompt text
  embeddings/
    service.py      # embed(): pick the configured backend
    backends.py     # hash, OpenAI-compatible API, local sentence-transformers
  llm/
    chat.py         # chat, chat_stream, urllib fallback
    transcribe.py   # speech to text and the multipart fallback
  rerank/
    service.py      # rerank(): fake, cross-encoder or listwise LLM
    backends.py     # the three implementations
```

`usage.py` is shared on purpose: embeddings and LLM both audit calls, and
neither should depend on the other for it. `rerank.backends` may use
`llm.chat`; the reverse is forbidden by the import contracts in
`pyproject.toml`.
