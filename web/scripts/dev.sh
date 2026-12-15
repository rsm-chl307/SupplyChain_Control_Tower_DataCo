#!/usr/bin/env bash
# Run the web API (:8000) and the React dev server (:5173) together. Ctrl+C stops both.
# Setup once: python -m venv .venv-api && .venv-api/bin/pip install -r api/requirements-test.txt
#             (cd web && npm install)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
.venv-api/bin/uvicorn api.main:app --reload --reload-dir api --port 8000 &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT
cd web && npm run dev
