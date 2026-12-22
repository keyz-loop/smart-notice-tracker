#!/usr/bin/env bash
set -euo pipefail

# Quick local developer setup (no Docker required for backend + web).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "==> Setting up Smart Notice Tracker at $ROOT"

if [[ ! -f "$ROOT/.env" ]]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  echo "Created .env from .env.example (edit secrets before deploying)."
fi

cd "$ROOT/backend"
if command -v uv >/dev/null 2>&1; then
  uv venv --python 3.12 .venv
  uv pip install --python .venv/bin/python -e ".[dev]"
else
  python3 -m venv .venv
  .venv/bin/pip install -e ".[dev]"
fi

cd "$ROOT/admin" && npm install
cd "$ROOT/website" && npm install
echo "==> Setup complete! Start backend with: cd backend && .venv/bin/uvicorn app.main:app --reload"
