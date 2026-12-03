# Contributing

Thanks for taking the time to improve engram. The project is single-user and
local-first; changes should keep the markdown vault as the source of truth and
the SQLite index disposable.

## Setup

```bash
git clone https://github.com/michaelatamuk/engram.git
cd engram
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,parsers]"
npm --prefix web ci
```

## Before a pull request

```bash
python -m unittest discover -s tests -t . -v
lint-imports
npm --prefix web run typecheck
npm --prefix web run lint
npm --prefix web run test
npm --prefix web run e2e
npm --prefix web run build
```

Use the `hash` embedder for deterministic tests. Do not commit `vault/`,
`data/`, `settings.toml`, model keys or generated `dist` files.

## Structure

- Keep the one-way dependency rule from
  [`docs/architecture.md`](docs/architecture.md). `lint-imports` enforces it.
- No single-module leaf folders or junk-drawer packages. The allowlist and
  module budgets live in `tests/unit/test_layout.py`.
- The web client uses feature folders under `web/src/`; see
  [`docs/gui.md`](docs/gui.md).
- Run exactly one server worker. CSRF, rate limits and background jobs are
  process-local.

## Slices

One slice is the smallest unit that ends with a demo, tests and docs. Name its
UI path or mark it operator-only. Update [`CHANGELOG.md`](CHANGELOG.md) and the
relevant document when behavior changes.

## Security

Do not open a public issue for an exploitable bug. Follow
[`SECURITY.md`](SECURITY.md).
