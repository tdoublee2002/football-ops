# Decisions register — review before implementation

## Confirmed
- Monorepo football-ops; app name ไอ้ลัค temporary; Next.js + FastAPI + Supabase + Railway + Vercel; no gateway/microservices/queue in MVP. Owner and Codex collaborate on requirements, design and implementation. The owner makes final decisions. Confirmed changes update the living specifications.
- Username/password or Facebook, admin approval; avatar human assigned by admin; role PLAYER/ADMIN + is_avatar. Guests sponsor-owned; 21 cap, FIFO; selective guest withdrawal.
- Pre-booking, post-booking, Wednesday independent review; threshold 12, target durations 1.5h/2.5h; before Wed22 three-team rule, late count rule; midnight venue cutoff; equal candidates shown; failed change preserves confirmed booking; notify slot change without forced re-registration; no “Happy Case” in UI.
- Electric Club/A1, vivid #345BFA, LINE Seed Sans, glass-inspired navigation, full-width solid white panel, solid CTA and avatars, glass limited to the A1 navigation and notification button, friendly premium, no grass-green brand. Payments deferred.
- Scheduler Supabase Cron GMT, backend Asia/Bangkok; four proposed jobs not activated. In-app all, push Admin/Avatar, manual Messenger share.

## Proposed implementation details (review in relevant slice)
- The weekend search window is 12:00–18:00 Bangkok. O1 below defines ranking and calendar precedence. The fixture increment remains provisional until the venue confirms it.
- Nine-table schema confirmed at conceptual level; physical column types/defaults, `football_ops` schema, enum storage, indexes, endpoint paths, typed payloads and error codes are draft. Separate runtime/migration roles; Alembic authority. Use DB transactional locks, dedup, optimistic concurrency for task outcome, non-exposed schema.
- Initial pool size 3 / max overflow 2; single replica; read-only venue adapter; job interval 15m, daily and weekly 09:00, Wednesday 22:00; frontend testing tools as needed.
- Explicit source of truth for actual booking, no optimistic capacity success, current membership from DB; secure JWT and cron; push endpoint SSRF mitigation.

## Open questions / gates (do not invent)
O1.1–O1.3 confirmed for M4. Sunday 09:00 prepares the next Saturday-keyed week. Keep an unfinished Sunday game current and allow work on its successor. Rank attainable duration, preferred day, then proximity to target start. Weekend new bookings require Admin approval at 12 or more players. Owner confirmed a preferred kickoff of 13:00 Asia/Bangkok, a 12:00–18:00 Saturday/Sunday window and a zero-minute match-day lead. After ranking by duration then day, use absolute distance to 13:00, with remaining ties decided by Admin. Kickoff must be strictly in the future. Recheck eligibility, current ranking and the match-day approval requirement at contact start.
O2 confirmed for offline M4. Use 15-minute cells and configurable 15-minute observation TTL, 30-minute booking increments and conditional polling. Fresh observation is required at selection and again before contact. Live verification of venue permission, rate, increments, release conditions and fees remains outstanding.
O3.1–O3.4 confirmed. Record offers separately from confirmed discrepancies. Require Admin disposition and explicit release on a replacement. An in-progress task retains exclusivity and can be flagged for review. KEEP persists for the same booking and count band. Wednesday 22:00 review, 22:15 reminder, 23:00 urgent alert, 23:45 final alert and Thursday 00:00 missed cutoff use Bangkok time. Human confirmation alone changes actual bookings.
O4 — Closed for M2 by D01–D04 below.
O5 — First admin is a manual verified-UUID bootstrap. FastAPI provisions on first authenticated access and serializes administrative edits to protect the last approved admin. Still open: account deletion/retention and Meta publishing/tester restrictions. Before accepting real users.
O6 — Final DB column/enum/API contracts review, runtime DB role/grants/RLS, integration test DB isolated from production, migrations release plan. Before applying production migrations.
O7–O9 are confirmed for M5. Retain personal inbox history for 90 days with per-recipient read state and a durable replay receipt. Retry transient push outcomes at 1, 5 and 15 minutes from the initial attempt, at most four attempts, subject to Retry-After, authorization and current relevance. Opt-in binds one installation to one account. Multiple devices are supported. Logout, revocation, account switching and loss of privileges invalidate delivery. The former operational-readiness and physical-device design checks remain release gates. See [M5 operations](M5_OPERATIONS.md).

This handoff reconstructs available discussion context; not a verbatim transcript. Missing field-level or edge-case decisions remain proposals/open, not silently asserted as approved. Owner reviews and updates register before Codex implements blocked decisions.

## Confirmed M2 decisions

| Decision | Rule |
|---|---|
| D01 | Approved members may register only guests, including same-name guests. The sponsor retains responsibility independently of their own participation. |
| D02 | Self-service requires an open session and a valid future kickoff. Confirmed kickoff takes precedence over proposed kickoff. Close exactly at kickoff. Wednesday review and the venue deadline do not affect registration. |
| D03 | Keep active participant IDs and queue positions through edits. Withdrawal preserves history. Rejoining creates a fresh entry at the back of the queue. |
| D04 | Defer administrative roster overrides. Approved admins register under the same rules as players. |

## Manual registration opening

The owner approved a self-service opening action on Admin Booking for the first real match. Admins enter a field, date and times, and explicitly distinguish a proposed schedule from a venue-confirmed booking. A proposed slot can accept registrations immediately. Actual confirmation is attributable to the Admin who received it. Preserve the roster through confirmation. The manual workflow uses the existing weekly session calendar, membership permissions, booking records and notification events.

The owner approved username/password signup during the Meta restriction. Admin verifies the person in the existing Messenger group. Store contact email separately from the Auth login identifier. Keep Supabase UUIDs as the membership anchor.
