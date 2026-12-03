# Deployment

## Local

```bash
pip install -e .
engram ingest
engram serve
```

## Container

```bash
docker build -f deploy/Dockerfile -t engram .
docker run -p 8080:8080 -e ENGRAM_TOKEN=secret engram
```

The image builds the client on `node:22`, installs on `python:3.12-slim`, runs
as the unprivileged `engram` user, ships `examples/vault` (never a personal
vault) and has a `/healthz` healthcheck. The index is rebuilt at boot.

## Process model

Run exactly one worker. CSRF, rate limits, the answer-stream semaphore and the
background loops live in the process, so `WEB_CONCURRENCY` above 1 is refused
at startup. The container, `engram serve` and the Render blueprint all pin a
single worker.

```bash
WEB_CONCURRENCY=1 engram serve
```

## TLS and allowed hosts

The process speaks plain HTTP. Terminate TLS at the tunnel or a reverse proxy
(Cloudflare Tunnel, Caddy, nginx); the PWA and install prompt require HTTPS or
localhost. Set `ENGRAM_ALLOWED_HOSTS` to the public hostname, for example:

```bash
ENGRAM_ALLOWED_HOSTS=notes.example.com engram serve
```

The server refuses other `Host` values, and state-changing requests from the
browser need a matching `Origin` and the CSRF token from `/api/csrf`.

## Tunnel

See `deploy/cloudflared.md`. The vault never leaves the machine; only
requests travel.

## Render

`deploy/render.yaml` is a blueprint. Create a new Blueprint from the repo,
then set `ENGRAM_TOKEN` (and optionally `ENGRAM_LLM_*`) in the dashboard.

Note that this path uploads the vault to the provider. For a personal
knowledge base the tunnel is the better default.

## Authentication

The UI serves every note. With `ENGRAM_TOKEN` set, HTTP Basic auth applies:
any username, the token as the password. Without it, the server binds to
127.0.0.1 and is meant to stay there.

The `Ask` endpoint spends model credits. Do not expose it without a token.
