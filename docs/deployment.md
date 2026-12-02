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

The image ships `examples/vault`, never a personal vault, and rebuilds the
index at boot. No persistent volume is required.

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
