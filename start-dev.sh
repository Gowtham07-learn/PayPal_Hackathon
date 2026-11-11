#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PY="$ROOT_DIR/backend/.venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "Backend virtualenv missing. Run ./setup.sh first."
  exit 1
fi

echo "Starting IntentShield Arena..."
echo "  Backend API : http://127.0.0.1:8000 (Docs: http://127.0.0.1:8000/docs)"
echo "  Frontend UI : http://localhost:5173"

(cd "$ROOT_DIR/backend" && "$VENV_PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
BACK_PID=$!
trap 'kill $BACK_PID 2>/dev/null || true' EXIT

(cd "$ROOT_DIR/frontend" && npm run dev)
