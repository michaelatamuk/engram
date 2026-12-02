#!/usr/bin/env bash
# Everything CI runs, in one command.
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH=src

echo "== ruff"
python -m ruff check src tests eval

echo "== mypy"
python -m mypy

echo "== tests"
python -m unittest discover -s tests -t .

if [ -f web/package.json ]; then
  echo "== web"
  (cd web && npm run typecheck && npm run test)
else
  echo "== web: no web/package.json yet, skipped"
fi

echo
echo "all checks passed"
