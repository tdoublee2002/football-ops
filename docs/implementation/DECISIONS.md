# Decisions register — review before implementation

## Confirmed
- Monorepo football-ops; app name ไอ้ลัค temporary; Next.js + FastAPI + Supabase + Railway + Vercel; no gateway/microservices/queue in MVP. Owner and Codex collaborate on requirements, design and implementation. The owner makes final decisions. Confirmed changes update the living specifications.
- Facebook only, admin approval; avatar human assigned by admin; role PLAYER/ADMIN + is_avatar. Guests sponsor-owned; 21 cap, FIFO; selective guest withdrawal.
- Pre-booking, post-booking, Wednesday independent review; threshold 12, target durations 1.5h/2.5h; before Wed22 three-team rule, late count rule; midnight venue cutoff; equal candidates shown; failed change preserves confirmed booking; notify slot change without forced re-registration; no “Happy Case” in UI.
- Electric Club/A1, vivid #345BFA, LINE Seed Sans, glass-inspired navigation, full-width solid white panel, solid CTA and avatars, glass limited to the A1 navigation and notification button, friendly premium, no grass-green brand. Payments deferred.
- Scheduler Supabase Cron GMT, backend Asia/Bangkok; four proposed jobs not activated. In-app all, push Admin/Avatar, manual Messenger share.

## Proposed implementation details (review in relevant slice)
- Saturday 12–18 preferred, Sunday fallback and duration priority; 30-minute booking increments. Exact precedence/calendar semantics not fully confirmed.
- Nine-table schema confirmed at conceptual level; physical column types/defaults, `football_ops` schema, enum storage, indexes, endpoint paths, typed payloads and error codes are draft. Separate runtime/migration roles; Alembic authority. Use DB transactional locks, dedup, optimistic concurrency for task outcome, non-exposed schema.
- Initial pool size 3 / max overflow 2; single replica; read-only venue adapter; job interval 15m, daily and weekly 09:00, Wednesday 22:00; frontend testing tools as needed.
- Explicit source of truth for actual booking, no optimistic capacity success, current membership from DB; secure JWT and cron; push endpoint SSRF mitigation.

## Open questions / gates (do not invent)
O1 — Week identity and rollover: Sunday 09:00 initialization vs Sunday fallback match; determine week key, whether prior session remains current, late Saturday/Sunday booking behavior; confirm preferred day vs longer slot precedence. Resolve before session scheduling.
O2 — Venue: validate permission to poll, allowed increments, request rate, candidate TTL/revalidation, venue contact workflow, replacement release confirmation and fees after cutoff. Before automated polling/real booking operations.
O3 — Booking review: persist/reset keep decision after headcount/slot changes; exact escalation timing and late cancellation handling; mismatch between requested and confirmed actual slot; handling in-progress obsolete task. Before task/review automation.
O4 — Closed for M2 by D01–D04 below.
O5 — First admin is a manual verified-UUID bootstrap. FastAPI provisions on first authenticated access and serializes administrative edits to protect the last approved admin. Still open: account deletion/retention and Meta publishing/tester restrictions. Before accepting real users.
O6 — Final DB column/enum/API contracts review, runtime DB role/grants/RLS, integration test DB isolated from production, migrations release plan. Before applying production migrations.
O7 — Push: retention/retry/invalid endpoint cleanup, shared devices, opt-in role changes, actual iOS PWA behavior; verify VAPID format compatibility with installed pywebpush, no key rotation without plan.
O8 — Operational readiness: DB connection from Railway, production build runtime evidence, logging, backup/restore, missed critical job recovery, no live cron until tests and venue approval. Verify cloud state without exposing secrets.
O9 — UI details not yet tested: contrast, safe areas and web glass fidelity on real devices. The official LINE Seed TH/EN webfonts are integrated and verified in Chrome. Sample names/data placeholders only.

This handoff reconstructs available discussion context; not a verbatim transcript. Missing field-level or edge-case decisions remain proposals/open, not silently asserted as approved. Owner reviews and updates register before Codex implements blocked decisions.

## Confirmed M2 decisions

| Decision | Rule |
|---|---|
| D01 | Approved members may register only guests, including same-name guests. The sponsor retains responsibility independently of their own participation. |
| D02 | Self-service requires an open session and a valid future kickoff. Confirmed kickoff takes precedence over proposed kickoff. Close exactly at kickoff. Wednesday review and the venue deadline do not affect registration. |
| D03 | Keep active participant IDs and queue positions through edits. Withdrawal preserves history. Rejoining creates a fresh entry at the back of the queue. |
| D04 | Defer administrative roster overrides. Approved admins register under the same rules as players. |
