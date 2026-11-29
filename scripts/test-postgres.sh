#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../backend"
password=$(openssl rand -hex 24)
container=$(docker run -d --rm -p 127.0.0.1::5432 -e POSTGRES_PASSWORD="$password" \
  -e POSTGRES_DB=football_ops_test postgres:17-alpine)
trap 'docker stop "$container" >/dev/null' EXIT
port=$(docker port "$container" 5432/tcp)
for ((i=0; i<60; i++)); do
  if docker exec "$container" pg_isready -h 127.0.0.1 -U postgres -q; then break; fi
  sleep 1
done
docker exec -i "$container" psql -X -v ON_ERROR_STOP=1 -U postgres -d football_ops_test <<SQL
CREATE ROLE migrator LOGIN PASSWORD '$password';
CREATE ROLE api_runtime LOGIN PASSWORD '$password';
CREATE SCHEMA auth;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
INSERT INTO auth.users VALUES ('00000000-0000-4000-8000-000000000001'),
                              ('00000000-0000-4000-8000-000000000002');
GRANT USAGE ON SCHEMA auth TO migrator;
GRANT REFERENCES (id) ON auth.users TO migrator;
CREATE SCHEMA football_ops AUTHORIZATION migrator;
GRANT USAGE ON SCHEMA football_ops TO api_runtime;
SQL
endpoint="127.0.0.1:${port##*:}/football_ops_test"
export MIGRATION_DATABASE_URL="postgresql://migrator:$password@$endpoint"
export TEST_RUNTIME_URL="postgresql://api_runtime:$password@$endpoint"
uv run --locked alembic upgrade head
uv run --locked alembic upgrade head
uv run --locked pytest tests/test_postgres.py tests/test_membership.py tests/test_matchday.py tests/test_bookings.py tests/test_automation.py tests/test_notifications.py
