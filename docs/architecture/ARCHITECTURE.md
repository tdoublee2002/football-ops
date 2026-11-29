# Architecture

## Confirmed shape
Monorepo `football-ops`; `frontend/` Next.js TypeScript PWA on Vercel, `backend/` FastAPI modular monolith on Railway; Supabase PostgreSQL and Auth; Supabase Cron + pg_net -> private-purpose HTTP endpoints with shared secret. No microservices, Redis, Celery, API gateway or separate scheduler in MVP. Browser only uses Supabase SDK for Auth; application data through FastAPI.

```mermaid
flowchart TD
  U[Player / Admin / Avatar] --> FE[Next.js PWA / Vercel]
  FE <--> AUTH[Supabase Auth / Facebook or password]
  FE -->|Bearer Supabase access JWT| BE[FastAPI / Railway]
  BE -->|SQLAlchemy async + Psycopg| DB[(Supabase PostgreSQL)]
  CRON[Supabase pg_cron + pg_net] -->|X-Cron-Secret| BE
  BE -->|Read-only availability checks| POLO[Polo booking site]
  BE -->|Web Push| PUSH[Browser push service]
  PUSH --> FE
```

## Existing baseline (GitHub checked through b99e24d; cloud setup owner-reported unless noted)
- Node 24.x; pnpm 12.9.1; root and frontend package.json pin package manager. Next 16.4.6, React 19.3.0, Tailwind 4.3.3, Base UI, TanStack Query, Motion, Lucide, Zod, date-fns and @date-fns/tz. Respect pnpm lock format. Vercel deployment succeeded according to owner after adding root package.json; do not assume exact runtime without checking logs.
- Python 3.14, uv, FastAPI/Uvicorn, Pydantic v2/settings, SQLAlchemy 2 async, Psycopg 3, Alembic, HTTPX, BeautifulSoup, PyJWT[crypto]. Ruff, Pyright, pytest/asyncio/cov. M0 adds connection-pool lifecycle, database readiness and isolated PostgreSQL tests. Frontend tests deferred; add Vitest/RTL and Playwright as needed.
- Railway `football-ops-api`, `/backend`, main, Railpack, Singapore, single replica, `/health`, target port 8080, Uvicorn `app.main:app --host 0.0.0.0 --port $PORT`. Railway deployment SUCCESS was verified for initial foundation. Health is liveness only, not DB readiness. Public URL https://football-ops-api-production.up.railway.app.
- Vercel frontend root `frontend`, https://football-ops-phi.vercel.app. Node 24; root packageManager pin; Corepack was attempted to resolve pnpm mismatch. Actual final build settings not independently verified. Supabase callback allowlist includes local and production `/auth/callback`; site URL production. CORS allowlist local and production exact origins; FastAPI reads an exact-origin allowlist from configuration.
- Production and local M3 use Supabase Singapore (`midvczbeaetkhxczixfw`, `ap-southeast-1`) through the TLS Session Pooler. Production runs M3 at `0004_booking_tasks` with restricted `api_runtime` and separate postgres migration credentials. The production Vercel function and Railway API both run in Singapore. Production Facebook PKCE and approved Admin access were verified after the 2026-11-29 switch. Sydney remains available for rollback. [Infrastructure and release verification](../implementation/SUPABASE_REGION_MIGRATION.md)
- Cron extensions pg_cron, pg_net, supabase_vault; timezone GMT; `/health` smoke test passed and temporary job removed (owner report). Vault secret names `football_ops_cron_secret`, `football_ops_api_url`. Production jobs not active.
- VAPID keys configured by owner; public and private keys separate; no delivery test yet. Local and production key pairs intended separate.

## Boundaries / modules (proposed)
`app/` with core config/db/auth, membership, sessions, participants, bookings, tasks, notifications, jobs, integrations/polo and push. Keep pure policy/decision functions separate from DB/network effects. Use typed service layer, repository helpers only as needed; no gratuitous abstractions. Route handlers delegate to use cases. FE features grouped by domain with shared `components/ui`, `lib/api`, `lib/supabase`. TanStack Query for server state, React local state for UI. Generate OpenAPI types when API contracts are finalized; native fetch/openapi-fetch, no Axios. Backend authoritative; no optimistic success for capacity-changing actions before server confirmation.

## Authentication/security
Next.js SSR PKCE with `@supabase/ssr`; explicit safe callback redirect; no open redirects. Supabase issues JWT (not Facebook token). FastAPI verifies signature via cached JWKS, issuer `<SUPABASE_URL>/auth/v1`, audience authenticated, expiry, subject, allowed algorithm (configured/verified ES256 or approved asymmetric alternative), reject missing/invalid claims. Authorize using current application membership and role from DB; do not trust user_metadata. Use non-exposed application schema and dedicated least-privilege runtime role; separate migration role; RLS/grants reviewed. Never expose secret keys or use production DB for tests. Auth user UUID is identity anchor. CORS exact configured origins; reject unauthorized internal calls; constant-time secret comparison, reject empty secret, no logging secrets. Restrict push endpoints against SSRF (HTTPS, supported providers/host policy, no private destinations/unsafe redirects). Logs avoid tokens, secrets, unnecessary personal data. The first admin is bootstrapped manually by verified UUID. Production readiness, data retention and backup strategy remain open gates.

## Environment contract
See tracked `.env.example` files; do not change names silently. FE: NEXT_PUBLIC_APP_NAME, NEXT_PUBLIC_API_URL, NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY, NEXT_PUBLIC_SITE_URL, NEXT_PUBLIC_VAPID_PUBLIC_KEY. BE: APP_NAME, ENVIRONMENT, LOG_LEVEL, TIMEZONE, DATABASE_URL, DB_POOL_SIZE, DB_MAX_OVERFLOW, SUPABASE_URL, SUPABASE_JWT_AUDIENCE, CORS_ALLOWED_ORIGINS, POLO_BOOKING_BASE_URL, CRON_SECRET, VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY, VAPID_SUBJECT. Production secrets live in platform variables/Vault. Never expose DB URL, VAPID private key, or cron secret to FE. No Facebook secret in app env. No real values in this handoff.

## Venue integration
Public read-only POC: GET `https://polobooking.ssdapp.net/booking_status?date=YYYY-MM-DD`; HTML table POLO1–4 with 15-minute cells classified `noreserve` / `reserve`; aggregate contiguous availability. POC demonstrated feasibility, not production contract. Fail closed on unknown HTML/missing rows; timeouts/backoff; no network access in tests. Verify authorization/terms and rate limits with venue before automated polling. Never call a write/booking endpoint. Human phone confirmation required.

## Operational constraints
Cron GMT; business timezone Asia/Bangkok, persist TIMESTAMPTZ, ISO 8601 with offset. Distinguish proposed and actual times. Job execution logs track backend completion, not merely cron enqueue success. Conditional polling, idempotency and cross-job locking. No active production jobs before approval. Use `make check` and locked installs. CI runs locked installs, application checks and isolated PostgreSQL verification. Alembic history lives in the private football_ops schema.

## M4 automation

Pure duration, ranking, calendar and action decisions live in booking_rules.py. FastAPI evaluates them inside the existing session transaction on changes to the roster and booking facts, or from the four authenticated internal jobs. The only observation sources are an in-memory fixture and an optional local HTML directory. No venue HTTP client is installed in this execution path. A future network adapter must observe outside the transaction and verify the facts again on reacquiring the lock. Use the [M4 operations guide](../implementation/M4_OPERATIONS.md) for configuration, execution receipts and activation gates.

## M5 communication path

FastAPI fans out small-club events in their originating PostgreSQL transaction. External pushes run under an independent leased delivery worker after commit. Browsers consume only authorized API results. Session-scoped manual sharing uses an authenticated fresh snapshot. The network-only PWA worker validates opaque bindings with Next.js and FastAPI before display and open. [Event matrix, operations and device acceptance](../implementation/M5_OPERATIONS.md)

Password signup uses the server-only FastAPI SUPABASE_SECRET_KEY to create a Supabase password account. Its internal address is the lowercase username SHA-256 hex digest at players.football-ops.invalid. Only that internal identifier is confirmed. The contact address is unverified user metadata. FastAPI requires the server-issued username marker and password AMR for email-provider tokens. The session uses the same SSR cookies and backend membership checks as Facebook.
