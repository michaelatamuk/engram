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
    parser/
      __init__.py      # build_parser: the root parser and command-group calls
      indexing.py      # ingest, find, ask, stats, reset, eval
      notes.py         # add, triage, memory, entities, links, history, restore,
                       # rm, trash, propose, proposals, properties, notes
      reading.py       # import, readwise, audio, digest, related, saved, research
      settings.py      # config, backup, export
      integrations.py  # doctor, watch, telegram, contradictions, feedback,
                       # table, mcp, serve
    commands/
      __init__.py
      index.py         # ingest, find, ask, stats, reset, eval
      notes/
        __init__.py    # re-exports every _cmd_* handler
        capture.py     # add, triage
        memory.py      # memory, entities
        links.py       # links
        history.py     # history, restore, rm, trash
        proposals.py   # propose, proposals
        properties.py  # properties, notes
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
  mcp.py               # MCP tools, audit and stdio
  mcp_http.py          # bearer auth, scopes, rate limit and HTTP transport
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
    static/            # built UI, SPA fallback, attachments, vault export
      __init__.py      # DIST_DIR and re-exports of the old static.py names
      files.py         # content types, missing-client page, file lookup
      downloads.py     # attachments, vault PDFs, vault export
      routes.py        # static routes, registered after every JSON route
    streaming.py       # NDJSON answers and the four-stream semaphore
    uploads.py         # multipart uploads, transcription proxy, shared pages
    routers/           # JSON endpoints grouped by surface
    contracts/         # OpenAPI contract, grouped by domain
      __init__.py      # re-exports every old schemas/requests name
      common.py        # Model, Body, Error, probes, Csrf, shared primitives
      search.py        # stats, search, ask, digest, related, tags, timeline,
                       # graph, neighbourhood, usage
      notes.py         # notes, links, properties, schema, bulk, capture
      reading.py       # reading, highlights, reviews, PDF
      settings.py      # settings, health, connection, impact
      operations.py    # feedback, verify, extract, exports, upload, jobs
    serve.py           # the Uvicorn runner and background loops
```

## Rules

- Commands are grouped by the domain they touch, not one module per command.
  Add a command to the matching `cli/commands/` module and register it in the
  matching `cli/parser/` module; `cli/app.py` stays the only entry point.
- `cli/runtime.py` owns `_connect` and stream reconfiguration; command modules
  call `runtime._connect(cfg)`, so tests patch one connection factory and every
  command is covered. There is no `app` <-> `commands` cycle.
- Telegram, watcher and doctor keep the transport/loop apart from the glue that
  the CLI calls. Their package `__init__` re-exports `run` (and the rest), so
  `patch("engram.interfaces.watcher.run")` and
  `patch("engram.interfaces.telegram.run")` keep working.
- `web/security/` is a facade over focused policy modules. `asgi.py` and the
  routers keep importing `security.<name>`; do not reach into a submodule from
  outside the package.
- `web/contracts/` is the OpenAPI contract. Keep each model in the domain
  module that owns it, put a request next to its response, and re-export new
  public names from `contracts/__init__.py`; a layout change must not alter the
  generated schema.
- `mcp.py` owns the tool surface and `mcp_http.py` owns the HTTP guard and
  transport; they change for different reasons and stay below the module
  budget.
