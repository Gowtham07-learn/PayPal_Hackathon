#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "==> Checking environment & prerequisites..."
if [ ! -f ".env" ]; then
  cp ".env.example" ".env"
  echo "Created .env from .env.example (edit .env to add API keys if desired)."
else
  echo "Preserving existing .env file."
fi

if [ ! -d "backend/.venv" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv backend/.venv --python 3.12
  else
    python3 -m venv backend/.venv
  fi
fi

VENV_PY="$ROOT_DIR/backend/.venv/bin/python"
echo "==> Installing backend dependencies..."
if command -v uv >/dev/null 2>&1; then
  uv pip install --python "$VENV_PY" -r backend/requirements.txt
else
  "$VENV_PY" -m pip install --upgrade pip
  "$VENV_PY" -m pip install -r backend/requirements.txt
fi

echo "==> Running migrations & seeding demo data..."
(cd backend && "$VENV_PY" -m alembic upgrade head)
"$VENV_PY" scripts/seed_demo.py

echo "==> Installing frontend dependencies..."
(cd frontend && npm install)

echo "Setup complete! Start development servers with: ./start-dev.sh"
