# interfaces

Every external surface: the CLI, the HTTP/JSON web app, MCP, Telegram and the
watcher. Code here may import `api`, `config` and the lower layers; nothing
below `interfaces` imports it. The `__init__.py` of each subpackage re-exports
the names of the module it replaced, so old import paths and console entry
points keep working.

```text
interfaces/
  cli/
    __init__.py        # re-exports main, build_parser, _connect, _reconfigure_streams
    app.py             # main, _reconfigure_streams, _connect
    parser.py          # build_parser and all argparse wiring
    commands/
      __init__.py
      index.py         # ingest, find, ask, stats, reset, eval
      notes.py         # add, triage, memory, entities, links, history,
                       # restore, rm, trash, properties, notes, propose, proposals
      reading.py       # import, readwise, audio, digest, related, saved, research
      settings.py      # config, backup, export
      integrations.py  # watch, telegram, mcp, serve, doctor,
                       # contradictions, feedback, table
  telegram/
    __init__.py        # re-exports Transport, HttpTransport, handle_update, drain, run
    transport.py       # Transport protocol, HttpTransport
    bot.py             # handle_update, drain, run
  watcher/
    __init__.py        # re-exports signature, poll, Watcher, run, SIGNATURE_KEY
    poll.py            # signature, poll, SIGNATURE_KEY
    service.py         # Watcher, run
  doctor/
    __init__.py        # re-exports Check, OK/WARN/FAIL, run, worst, format_checks
    checks.py          # Check, reachable/writable helpers, run
    report.py          # worst and the printable lines
  mcp/
    server.py          # the MCP server; intentionally one module
  web/
    asgi.py            # create_app() and the serve() compatibility entry point
    security/
      __init__.py      # re-exports every public name of the old security.py
      config.py        # cfg_of, settings_mtime, reload_cfg
      net.py           # host_ok, origin_ok, client_ip, rate limiting state
      headers.py       # CSP, secure, error, unauthorized, fail
      limits.py        # MAX_JSON_BODY, MAX_UPLOAD_BODY, MULTIPART_PATHS,
                       # BodyLimitMiddleware, body-too-large helpers
      guard.py         # ensure_single_worker, install, middleware, exception handlers
      probes.py        # router, healthz, readyz, csrf
    static.py          # built UI, SPA fallback, attachments, vault export
    streaming.py       # NDJSON answers and the four-stream semaphore
    uploads.py         # multipart uploads, transcription proxy, shared pages
    routers/           # JSON endpoints grouped by surface
    requests.py        # request models (contract)
    schemas.py         # response models (contract)
    serve.py           # the Uvicorn runner and background loops
```

## Rules

- Commands are grouped by the domain they touch, not one module per command.
  Add a command to the matching `cli/commands/` module and register it in
  `cli/parser.py`; `cli/app.py` stays the only entry point.
- `cli/app.py` owns `_connect`; command modules call `app._connect(cfg)` rather
  than importing the function by value, so tests can patch one connection
  factory and every command is covered. This is the only package-internal
  import cycle (`app` -> `parser` -> `commands` -> `app`); it resolves at import
  time and needs no lazy imports.
- Telegram, watcher and doctor keep the transport/loop apart from the glue that
  the CLI calls. Their package `__init__` re-exports `run` (and the rest), so
  `patch("engram.interfaces.watcher.run")` and
  `patch("engram.interfaces.telegram.run")` keep working.
- `web/security/` is a facade over focused policy modules. `asgi.py` and the
  routers keep importing `security.<name>`; do not reach into a submodule from
  outside the package.
- `web/schemas.py` and `web/requests.py` are the OpenAPI contract. They stay
  whole; a layout change must not alter the generated schema.
- `mcp/server.py` stays one module: splintering the server would not buy a
  domain boundary.
