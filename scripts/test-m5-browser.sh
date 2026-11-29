#!/usr/bin/env bash
# Run from any directory. Uses a fresh PostgreSQL and fixture-only OAuth. No live push.
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"
temp=$(mktemp -d)
password=$(openssl rand -hex 24)
container=$(docker run -d --rm -p 127.0.0.1::5432 -e POSTGRES_PASSWORD="$password" -e POSTGRES_DB=football_ops_test postgres:17-alpine)
pids=()
cleanup(){
  for pid in "${pids[@]:-}"; do if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi; done
  docker stop "$container" >/dev/null
}
trap cleanup EXIT
# Refuse port collisions before starting any fixture.
for port in 4821 4822 4823; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null; then echo "Fixture port $port already in use"; exit 1; fi
done
until docker exec "$container" pg_isready -h 127.0.0.1 -U postgres -q; do sleep .25; done
docker exec -i "$container" psql -X -v ON_ERROR_STOP=1 -U postgres -d football_ops_test <<SQL
CREATE ROLE migrator LOGIN PASSWORD '$password';
CREATE ROLE api_runtime LOGIN PASSWORD '$password';
CREATE SCHEMA auth;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
INSERT INTO auth.users VALUES ('00000000-0000-4000-8000-000000000001'),('00000000-0000-4000-8000-000000000002'),('00000000-0000-4000-8000-000000000003');
GRANT USAGE ON SCHEMA auth TO migrator;
GRANT REFERENCES (id) ON auth.users TO migrator;
CREATE SCHEMA football_ops AUTHORIZATION migrator;
GRANT USAGE ON SCHEMA football_ops TO api_runtime;
SQL
hostport=$(docker port "$container" 5432/tcp)
export MIGRATION_DATABASE_URL="postgresql://migrator:$password@$hostport/football_ops_test"
export DATABASE_URL="postgresql://api_runtime:$password@$hostport/football_ops_test"
export SUPABASE_SECRET_KEY=sb_secret_fixture
export SUPABASE_URL=http://127.0.0.1:4822 PUSH_DELIVERY_ENABLED=false
export NEXT_PUBLIC_SUPABASE_URL="$SUPABASE_URL" NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_fixture
export NEXT_PUBLIC_API_URL=http://127.0.0.1:4823 NEXT_PUBLIC_SITE_URL=http://127.0.0.1:4821
export NEXT_PUBLIC_VAPID_PUBLIC_KEY=$(node -e 'const k=require("node:crypto").createECDH("prime256v1");console.log(k.generateKeys().toString("base64url"))')
cd backend
uv run --locked alembic upgrade head
docker exec -i "$container" psql -X -v ON_ERROR_STOP=1 -U migrator -d football_ops_test < ops/prepare-matchday.sql
docker exec -i "$container" psql -X -v ON_ERROR_STOP=1 -U migrator -d football_ops_test <<'SQL'
INSERT INTO football_ops.users(id,role,membership_status,display_name) VALUES
('00000000-0000-4000-8000-000000000001','ADMIN','APPROVED','Test Admin'),
('00000000-0000-4000-8000-000000000002','PLAYER','APPROVED','Test Player');
SQL
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 4823 --no-access-log >"$temp/api.log" 2>&1 &
pids+=($!)
.venv/bin/uvicorn --app-dir tests/browser provider:app --host 127.0.0.1 --port 4822 --no-access-log >"$temp/auth.log" 2>&1 &
pids+=($!)
cd "$root/frontend"
pnpm build
node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 4821 >"$temp/web.log" 2>&1 &
pids+=($!)
for ((i=0;i<50;i++)); do if curl -fsS -o /dev/null "$NEXT_PUBLIC_SITE_URL" 2>/dev/null; then break; fi; sleep .2; done
echo "Local browser server logs in $temp"
FIXTURE_CONTAINER="$container" pnpm exec playwright test --config=tests/m5.config.ts
