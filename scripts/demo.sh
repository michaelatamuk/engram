#!/usr/bin/env bash
# A deterministic demo: no model endpoint, no personal data.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export ENGRAM_HOME="${ENGRAM_HOME:-$(mktemp -d)}"
export ENGRAM_EMBED=hash
export ENGRAM_EMBED_DIM=256
export ENGRAM_LLM_BASE_URL="${ENGRAM_LLM_BASE_URL:-http://127.0.0.1:9/v1}"

mkdir -p "$ENGRAM_HOME"
cp -R "$ROOT/examples/vault" "$ENGRAM_HOME/vault" 2>/dev/null || true
mkdir -p "$ENGRAM_HOME/vault/demo"
cat > "$ENGRAM_HOME/vault/demo/kafka.md" <<'EOF'
# Why we dropped Kafka

We dropped Kafka because of operational cost. The queue was replaced with
SQLite-backed jobs for this single-user product.
EOF
cat > "$ENGRAM_HOME/vault/demo/storage.md" <<'EOF'
# Index storage decision

The index uses SQLite with WAL. The trade-off is a single writer, which is fine
for a personal knowledge base.
EOF
cat > "$ENGRAM_HOME/vault/demo/rollout.md" <<'EOF'
# Atlas rollout plan

The rollout runs in three waves: a small internal group, then the wider team,
then everyone.
EOF

echo "vault: $ENGRAM_HOME/vault"
python -m engram ingest
python -m engram find "why did we drop kafka"
python -m engram find "index storage decision"
python -m engram find "rollout plan"
echo
echo "opening http://127.0.0.1:7850"
exec python -m engram serve --port 7850
