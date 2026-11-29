# Football Ops Singapore cutover

## Release and verified state

The owner approved a fresh Singapore database for the deployed M3 commit `2dbc994`. Sydney data, Auth identities and membership UUIDs stay in Sydney. Users sign in again and receive new memberships. Production switched to Singapore on 29 November 2026 at approximately 10:38 Bangkok time. Sydney remains available for rollback.

| Component | Verified on 2026-11-29 (Bangkok) |
| --- | --- |
| Singapore | Project `midvczbeaetkhxczixfw`, region `ap-southeast-1`. Session Pooler `aws-1-ap-southeast-1.pooler.supabase.com:5432`, TLS required. |
| Database | Eight application tables at `0004_booking_tasks`. The postgres role owns the private schema and its tables. The migration login is `postgres` because the dedicated migrator lacks Auth schema and FK reference privileges. Alembic was rerun online twice. The runtime login is `api_runtime`, has no CREATE on the schema, and cannot bypass RLS. PostgREST rejects the private schema. |
| Authentication | Facebook enabled, same Meta app, both provider callbacks registered. Site URL is the production frontend. Exact production and localhost callback URLs allowed. ES256 JWKS, audience `authenticated`. Actual local PKCE sign-in created a fresh pending player. The verified session UUID was bootstrapped to APPROVED ADMIN and checked on Matchday, Profile, Booking, Tasks and Members. |
| Automation | pg_cron, pg_net and supabase_vault installed. Cron timezone GMT, zero jobs. Both Vault entries verified. The stored Cron secret matches the live Railway production value. Live venue polling and notification delivery stay disabled. |
| Tests | Clean M3 checkout: make check passed (5 unit tests, 7 database-dependent skips), isolated make test-postgres passed all 9, including registration, membership and booking. Warm development-machine SQL round-trip median 40 ms (five Singapore samples), versus 309 ms for Sydney. |
| Hosting after switch | Railway deployment `8cbbbee8-c3fc-47cb-8167-c119745cecc2` succeeded in `asia-southeast1-eqsg3a`. Vercel promoted READY deployment `dpl_FTav6dZ4Gif6nt3FhMutFeX3xdZF` to the production alias. Both used commit `2dbc9948f7c60d7f5114b9648a8dcb45ff4ffb25`. The dynamic callback returned 307 with edge and function both in `sin1` (previously function `iad1`). |
| Production authentication | The former Sydney session first loaded its Admin profile, then received 401 on /api/v1/me against the Singapore backend. After promotion, fresh Facebook consent and the PKCE callback on the production alias opened Matchday. The Members screen displayed the verified Singapore UUID, APPROVED status and ADMIN role. The Singapore database confirmed the same user has a Facebook identity. |
| Production smoke | Health and database readiness returned 200. Profile, Action Center, Booking, Tasks and Members loaded. Railway recorded 200 for the session, booking and Admin list APIs. Smoke window 10:38–10:40 Bangkok: 32 HTTP 200s and the single expected Sydney 401. The fresh database had one Auth user, one Facebook identity, zero football sessions and zero Cron jobs. |
| Configuration changes | Railway production: `DATABASE_URL`, `SUPABASE_URL`. Vercel production: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. Original Preview records retained. Local configuration also uses Singapore, with separate `MIGRATION_DATABASE_URL`. Automatic production domain assignment was restored after manual promotion. |

## Measured production performance

Successful Railway `/api/v1/me` request duration had a median of 1,048 ms on the previous deployment (27 requests, 1,023–4,067 ms) and 19 ms on Singapore (11 requests, 17–33 ms). From the development machine, five Production `/ready` calls took 59, 55, 54, 95 and 54 ms versus 901–1,078 ms in the Sydney baseline. These samples span different traffic windows.

Warm browser visits to Booking and Tasks took 746 ms and 694 ms respectively from automated click to observation of the destination text. These include browser automation overhead. Frontend rendering, session handling and separate membership and business API requests still contribute. No like-for-like pre-cutover browser timing was collected for these clicks.

## Deployment and recovery

1. Retain the previous Railway deployment `8c94c9db-f50e-4451-acc6-95b2fd2b423d`, Vercel deployment `dpl_C4JAGuGo6Lmp88Bq5ZYpjgmGj8uC`, Sydney configuration and the verified encrypted backup. The encrypted Railway recovery settings use the same Keychain account as the Sydney backup. Stage the pinned M3 frontend with Singapore production-only Supabase URL and publishable key. Preserve the Preview environment. Configure the Vercel function region where supported.
2. Switch Railway's database connection and Auth issuer together. Check health, database readiness and rejection of the old issuer. Promote the prepared frontend. Verify real Facebook login, approved owner, Matchday and management screens against the production alias, and check the dynamic runtime region.
3. Record deploy IDs, readiness timings and zero active Cron jobs. Keep M4 and its migration outside this release.
4. On failure, suspend application writes and retain snapshots of both databases. Verify whether Singapore accepted writes, including new sign-ins, before routing back. The projects have independent identities: reconcile by verified identity with owner review before importing any post-cutover updates. Keep both datasets until reconciliation is verified. Restore the previous pair of deployment configurations together.

## Sydney inventory

| Area | Observed |
| --- | --- |
| Database | PostgreSQL 17.12. `football_ops.alembic_version` has one row, `0004_booking_tasks`. Use deployed M3 code for verification. Local revision 0005 belongs to a different release. |
| App objects | Eight tables, one booking_events view and the participant queue sequence. One APPROVED ADMIN. Zero football_sessions, participants, registration_versions, booking_candidates, field_bookings and booking_tasks. |
| Identity | One auth user with one Facebook identity, joined to the existing approved Admin by UUID. Zero identity orphans and zero unvalidated application FKs. Facebook enabled in public Auth settings. The public JWKS advertises EC/ES256. Backend requires ES256, matching issuer, authenticated audience, valid expiry, UUID subject and Facebook provider. |
| Roles | Source migration connection is postgres. Custom api_runtime can log in and has no superuser, role creation, database creation or RLS bypass. Table reads and restricted writes include column-level grants. Restore role attributes, memberships and object ACLs and provision a fresh target password. |
| Extensions | pg_cron 1.6.4, pg_net 0.20.4, pg_stat_statements 1.11, pgcrypto 1.3, plpgsql 1.0, supabase_vault 0.3.2 and uuid-ossp 1.1. Vault has two entries. Cron has zero jobs. Storage has zero buckets and objects. |
| URLs | Dashboard Site URL https://football-ops-phi.vercel.app/. Redirects http://localhost:3000/auth/callback and https://football-ops-phi.vercel.app/auth/callback. Meta also needs the new Supabase HTTPS /auth/v1/callback alongside the existing callback. |
| Infrastructure | Vercel production deployment reports iad1. Prior runtime probe confirmed iad1. Railway runs the API in Singapore. Keep regions and deployed code constant when comparing database placement. |
| Performance | Five warm SELECT 1 round trips from the development machine were 266, 316, 366, 244 and 309 ms. Production Railway /health took 54–447 ms and /ready took 901–1,078 ms (four successful requests each from this machine). These include HTTP transport. Prior Chrome baseline includes six screens, cold/warm visits, membership timings and click-to-data latency in an isolated fixture. Those simulated RTTs do not measure a production member session. [Baseline and traces](navigation-audit/README.md) |

## Sydney recovery evidence

Encrypted snapshot `20261128T193718Z` was captured with one exported PostgreSQL snapshot. It contains a full custom-format database archive, separate application and Auth archives, and an encrypted supplement with recoverable Vault values, Cron configuration and runtime role metadata. Native PostgreSQL dump utilities were used for the shared snapshot. Each archive passed authenticated decrypt/readback, catalog listing and full decoding. The encrypted files and manifest are in the owner’s Library/Application Support/FootballOps/Backups directory, outside the repository. The matching key is in macOS Keychain.

An isolated PostgreSQL 17 restore ran with a RAM-backed data directory and no external network on the database container. The restored Auth and application data matched Sydney for all eight application table counts, Auth UUIDs, Facebook provider/identity links, member role and approval status, runtime column grants and the Alembic revision.
