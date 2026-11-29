#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"

for port in 3000 8000; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null; then
    echo "Port $port is already in use. Stop its server before running make dev." >&2
    exit 1
  fi
done

cd backend
PUSH_DELIVERY_ENABLED=false CRON_SECRET='' \
  .venv/bin/uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000 --reload &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true' EXIT
trap 'exit 130' INT TERM
for ((attempt=0; attempt<50; attempt++)); do
  kill -0 "$api_pid"
  if curl -fsS http://127.0.0.1:8000/ready >/dev/null 2>&1; then break; fi
  sleep 0.2
done
curl -fsS http://127.0.0.1:8000/ready >/dev/null
cd "$root/frontend"
# Browsers share localhost cookies across ports, including chunked OAuth sessions.
NODE_OPTIONS="${NODE_OPTIONS:+$NODE_OPTIONS }--max-http-header-size=65536" \
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 NEXT_PUBLIC_SITE_URL=http://localhost:3000 \
  pnpm dev --hostname 127.0.0.1 --port 3000
