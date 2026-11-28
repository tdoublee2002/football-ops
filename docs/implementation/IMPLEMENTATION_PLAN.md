# Implementation plan — proposed vertical slices

Review and approve one milestone at a time. Do not hand Codex a blanket instruction to implement all of MVP. Before each PR, finalize any relevant open decisions and API/schema. Use isolated test DB/fixtures. No production migrations, live polling, or scheduler activation without explicit owner approval.

| Milestone | Scope / acceptance criteria |
|---|---|
| M0 Foundation hardening | Settings loading, CORS, DB engine/lifespan, readiness, Alembic baseline (no production migration), isolated PG tests, CI quality gates; preserve current /health. Verify locked installs and current builds. Resolve O6 relevant pieces. |
| M1 Identity & membership | Supabase SSR PKCE, callback, JWT verification, user provisioning, first-admin procedure, membership and role enforcement, login/pending/profile/admin approval screens. Tests invalid token/issuer/audience, pending/rejected/suspended, forbidden member actions, approved routes. Resolve O5. |
| M2 Matchday & roster | Session read/manual test creation, A1 home, roster, join/add guest/withdraw and FIFO promotion; DB transactions and API types. Tests thresholds/21 cap, simultaneous join, duplicates, sponsor ownership, selective withdrawal, waitlist promotion, session state guards. Resolve relevant O1/O4. |
| M3 Booking & human tasks | Actual booking and candidate distinction, task creation/assignment/outcome, admin booking/action center and avatar task views. Tests equal candidates, unauthorized task access, stale result, failure preserves old booking, successful replacement/cancel, notification event. Resolve O2/O3. |
| M4 Automation | Venue parser fixtures, pure decision matrix/process A/B/C, internal secret endpoints, job logs/idempotency/locking/recovery; cron definitions stored as reviewed deployment instructions, not activated. Tests every boundary and matrix row, Wednesday at 22:00 independently, no calls when settled, conflicting jobs, stale candidate, missed critical window. Resolve O1–O3 and venue permission before live polling. |
| M5 Notifications & PWA | In-app notifications/read state, Messenger share, manifest/service worker, push subscription APIs and dispatcher for Admin/Avatar only. Tests recipient isolation, stale/invalid subscription, push failure doesn't corrupt state, SSRF controls, copy from real state. Device verification before release. Resolve O7/O9. |
| M6 Release readiness | E2E player/admin/avatar flows; preview and production health/readiness; Meta live/tester access and privacy/deletion requirements; backup/recovery, monitoring, reviewed migrations, cron activation only after authorization. Verify O8 and all open launch gates. |

## Per-milestone handoff template
- Goal, in-scope / out-of-scope, files/specs to read, relevant decisions closed, expected changes/migrations, acceptance tests, visual target where relevant.
- Codex returns summary, changed files, actual tests and results, limitations, open questions, screenshots for visual changes. No automatic merge/deploy.
- Human reviews against specs. Update decisions only on approval. Then proceed to next slice.

## Quality gate
`make check` runs FE lint/format/typecheck/build and BE Ruff/format/Pyright/pytest. Add FE unit/component/E2E gates when tests introduced; do not claim existing make test covers FE. Use `pnpm install --frozen-lockfile`, `uv sync --locked`; no unnecessary lockfile churn. No venue access in tests. Use actual PostgreSQL for concurrency and transaction assertions. Review secrets in staged diff; keep platform configuration separate. CI initially runs without production credentials.

## First Codex prompt (review only; no implementation yet)
Read root AGENTS.md, frontend/AGENTS.md and docs/README.md with all linked specs. Inspect the current repository foundation. Do not modify files, deploy, migrate, or access production secrets. Report: (1) current repo alignment with specs, (2) contradictions or blocking open decisions for M0, (3) proposed M0 PR scope and acceptance criteria, (4) test and migration strategy. Stop for owner review before writing implementation.
