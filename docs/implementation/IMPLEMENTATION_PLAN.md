# Implementation plan — approved roadmap

The owner approved M0–M6. Keep each slice independently reviewable and adapt its scope with feedback. An explicit implementation request authorizes work within the agreed scope. Do not hand Codex a blanket instruction to implement all of MVP. Before each PR, finalize any relevant open decisions and API/schema. Use isolated test DB/fixtures. No production migrations, live polling, or scheduler activation without explicit owner approval.

| Milestone | Scope / acceptance criteria |
|---|---|
| M0 Foundation hardening | Settings loading, CORS, DB engine/lifespan, readiness, Alembic baseline (no production migration), isolated PG tests, CI quality gates; preserve current /health. Verify locked installs and current builds. Resolve O6 relevant pieces. |
| M1 Identity & membership | Supabase SSR PKCE, callback, JWT verification, user provisioning, first-admin procedure, membership and role enforcement, login/pending/profile/admin approval screens. Tests invalid token/issuer/audience, pending/rejected/suspended, forbidden member actions, approved routes. Manual verified-UUID bootstrap and transactional last-admin protection implemented locally. Owner verified the pending screen with a real session after migration to 0002_members. Live first-admin bootstrap completed and the approved admin role was verified after commit. Approval of another live member through the UI remains unverified. |
| M2 Matchday & roster | Session read/manual test creation, A1 home, roster, join/add guest/withdraw and FIFO promotion; DB transactions and API types. Tests thresholds/21 cap, simultaneous join, duplicates, sponsor ownership, selective withdrawal, waitlist promotion, session state guards. D01–D04 confirmed. Internal Release 0.1 uses one operator-prepared session. M4 adds weekly scheduling. |
| M3 Booking & human tasks | Actual booking and candidate distinction, task creation/assignment/outcome, admin booking/action center and avatar task views. Tests equal candidates, unauthorized task access, stale result, failure preserves old booking, successful replacement/cancel, notification event. The manual workflow is implemented for local review. M4 resolves the manual exception policies. |
| M4 Automation | Venue parser fixtures, pure decision matrix/process A/B/C, internal secret endpoints, job logs/idempotency/locking/recovery; cron definitions stored as reviewed deployment instructions, not activated. Tests every boundary and matrix row, Wednesday at 22:00 independently, no calls when settled, conflicting jobs, stale candidate, missed critical window. O1–O3 confirmed for local acceptance. Live adapter validation, critical alert delivery, venue conditions and explicit activation remain gates. |
| M5 Notifications & PWA | In-app notifications/read state, Messenger share, manifest/service worker, push subscription APIs and dispatcher for Admin/Avatar only. Tests recipient isolation, stale/invalid subscription, push failure doesn't corrupt state, SSRF controls, copy from real state. O7–O9 confirmed. See [local acceptance and physical-device gate](M5_ACCEPTANCE.md). |
| M6 Release readiness | E2E player/admin/avatar flows; preview and production health/readiness; Meta live/tester access and privacy/deletion requirements; backup/recovery, monitoring, reviewed migrations, cron activation only after authorization. Verify all open launch gates. |

## Delivery decisions

- M0 establishes infrastructure and Alembic history only. Add domain migrations with their consuming milestones. Use isolated PostgreSQL for integration and concurrency tests.
- M1 owns first-admin bootstrap. M2 commits self and guest registration as one transaction, preserving participant identities and stable FIFO order.
- Keep the M3/M4 booking decision core pure. Keep reads, writes and venue access in the surrounding execution code. Scheduled jobs must tolerate overlap, retries, failures and missed critical deadlines.
- M2, M3, M4 and M5 each provide an opportunity for an internal release and feedback. M6 remains a separate release-readiness phase. Defer non-blocking visual polish until the core workflows work end to end.

## Per-milestone handoff template
- Goal, in-scope / out-of-scope, files/specs to read, relevant decisions closed, expected changes/migrations, acceptance tests, visual target where relevant.
- Codex returns summary, changed files, actual tests and results, limitations, open questions, screenshots for visual changes. No automatic merge/deploy.
- Human reviews against specs. Update decisions only on approval. Then proceed to next slice.

## Quality gate
`make check` runs FE lint/format/typecheck/build and BE Ruff/format/Pyright/pytest. Add FE unit/component/E2E gates when tests introduced; do not claim existing make test covers FE. Use `pnpm install --frozen-lockfile`, `uv sync --locked`; no unnecessary lockfile churn. No venue access in tests. Use actual PostgreSQL for concurrency and transaction assertions. Review secrets in staged diff; keep platform configuration separate. CI initially runs without production credentials.
