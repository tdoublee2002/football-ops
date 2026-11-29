# Football Ops

A private football session and booking management platform.

Product name: ไอ้ลัค (working title).

## Technology Stack

- Frontend: Next.js, TypeScript, Tailwind CSS, pnpm
- Backend: FastAPI, Python 3.14, uv
- Database: PostgreSQL (Supabase)
- Authentication: Supabase Auth with Facebook OAuth
- Hosting: Vercel and Railway

## Prerequisites

- Node.js 24.x
- pnpm 12.9.1
- Python 3.14
- uv
- Make

## Getting Started

```bash
make install
```

Copy the environment variable templates and configure the required values when available.

```bash
cp frontend/.env.example frontend/.env.local
cp backend/.env.example backend/.env
```

For day-to-day development and manual testing, run this from the repository root:

```bash
make dev
```

Open http://localhost:3000. Next.js and FastAPI reload edits from the main working tree. Facebook sign-in uses the public Supabase settings in `frontend/.env.local`. Configure the same issuer in `backend/.env` and set its `DATABASE_URL` to the Singapore project’s restricted runtime connection. Manual changes affect the shared application data. The launcher starts only the two application servers. It does not run migrations, Cron, live venue polling or push delivery. Features that depend on a pending production migration become available after its approved rollout. Docker is used separately for isolated integration and browser tests.

To run individual services with separately managed environment settings:

```bash
make dev-fe
make dev-be
```

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- API documentation: http://localhost:8000/docs

## Quality Checks

```bash
make check
make test-postgres
```

The PostgreSQL test target needs Docker. It creates a fresh PostgreSQL 17 container on a random loopback port with disposable credentials, exercises migrations and readiness, and removes the container on exit. Run it alongside the standard checks. CI runs both on pushes and pull requests.

The API reads settings from the process environment. `make dev-be` also loads `backend/.env`. Set `DATABASE_URL` to the PostgreSQL runtime connection and `CORS_ALLOWED_ORIGINS` to a JSON array of exact frontend origins. `GET /health` reports process liveness. `GET /ready` runs a bounded database probe and returns 503 when the database is unavailable.

For an approved target, provision the private `football_ops` schema with a migration owner. Give the runtime role schema USAGE and grant table DML incrementally with each feature migration. Keep migration credentials out of the running API. From `backend/`, supply the migration owner's URL as `MIGRATION_DATABASE_URL` and run `uv run --locked alembic upgrade head`. The M0 baseline records the revision in that schema. Production provisioning and migrations require owner approval.

## Identity and membership

Use the project's public HTTPS URL for `SUPABASE_URL`, set `SUPABASE_JWT_AUDIENCE=authenticated`, and configure the matching frontend publishable key and fixed site URL. Enable Facebook in Supabase and allow the exact frontend `/auth/callback` URL. FastAPI uses the issuer's ES256 public JWKS. An environment using a different signing algorithm needs explicit review. The API runtime reads membership from the private database.

The M1 migration owner needs schema USAGE and REFERENCES on `auth.users(id)`. The application table references Supabase UUIDs and grants limited DML to `api_runtime`. Keep `football_ops` outside Data API exposed schemas.

To bootstrap the first admin, have the intended operator log in and reach the pending screen. Independently verify their identity and exact UUID in Supabase Auth. In a reviewed psql session as migration owner against the intended database, run:

```sql
\set verified_uuid 'verified-supabase-user-uuid'
\i backend/ops/bootstrap-first-admin.sql
```

Expect one returned UUID and `UPDATE 1`. Zero rows means no change. Check the UUID, pending status and whether an approved admin already exists. Subsequent membership changes are made by an approved admin. Never select the bootstrap account by display name. Production migrations and bootstrap are separate operator actions.

## Project Structure

- `frontend/` - Next.js application
- `backend/` - FastAPI application
- `docs/` - Product and technical specifications

## Project Status

M1 implements identity and membership. M2 stores Matchday registration in PostgreSQL. In an isolated database upgraded through 0003_matchday, run backend/ops/prepare-matchday.sql as schema owner to prepare one explicitly proposed game. The seed is separate from migrations. The real release requires a separately reviewed session and authorization.
