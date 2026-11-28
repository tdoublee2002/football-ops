# Database design — nine-table baseline

Confirmed: nine application tables below, PostgreSQL, UUID identities where applicable, current member identity references `auth.users`, one active confirmed booking per session, guests have no account, FIFO and capacity 21. Detailed physical column names/types/defaults below are a **proposed migration contract** reconstructed from the discussion; review before implementation. M1 creates football_ops.users only. See revision 0002_members for the implemented columns and runtime grants. Use Alembic as application-schema migration authority (do not manage auth schema); schema name `football_ops` proposed. All times timezone-aware (`timestamptz`) unless date-only. UUIDs can be application-generated. Avoid relying on Data API access. Add appropriate constraints, indexes, grants and RLS where applicable.

| Table | Key columns / constraints |
|---|---|
| `users` | `id uuid PK REFERENCES auth.users(id)`, `display_name text`, optional `avatar_url`, `role` PLAYER/ADMIN, `membership_status` PENDING/APPROVED/REJECTED/SUSPENDED, `is_avatar bool`, timestamps; approval actor/time proposed. Role defaults PLAYER, status PENDING, avatar false. |
| `football_sessions` | `id uuid PK`, `week_key date UNIQUE` (meaning open), `status`, `proposed_start_at`, `proposed_end_at`, `proposed_field_code` nullable until candidate, `max_players` default 21/check 21 for MVP, `review_at`, `cancellation_cutoff_at`, timestamps. Actual time from active field_booking. |
| `participants` | `id uuid PK`, `session_id FK`, `user_id nullable FK users` (null = guest), `responsible_user_id NOT NULL FK users`, `display_name`, `status` CONFIRMED/WAITLISTED/WITHDRAWN, `queue_order bigint` per session, timestamps incl withdrawal if needed. Non-guest responsible_user_id equals user_id. Partial unique active (session_id,user_id) when user_id nonnull; queue order unique per session or equivalent stable tie-breaker. Guest dedup not based solely on name. |
| `field_bookings` | `id uuid PK`, `session_id FK`, `field_code`, `start_at`, `end_at`, `status` CONFIRMED/CANCELLED/REPLACED, `booked_by FK users`, optional confirmed_at/venue reference and replacement relation, timestamps; check end > start; partial unique session_id WHERE status CONFIRMED. |
| `booking_candidates` | `id uuid PK`, `session_id FK`, `field_code`, `start_at`, `end_at`, `observed_at`, `available_until`, `status` AVAILABLE/SELECTED/UNAVAILABLE/SUPERSEDED, `selected_by nullable FK users`, timestamps; end > start; freshness and uniqueness policy proposed. |
| `booking_tasks` | `id uuid PK`, `session_id FK`, `type`, `status`, `assigned_to nullable FK users`, `assigned_by nullable FK users`, `payload jsonb`, `result jsonb nullable`, `dedup_key`, `due_at nullable`, timestamps; indexed assignee/status and active dedup; ensure conflict prevention for booking mutations. |
| `notifications` | `id uuid PK`, `user_id FK`, optional `session_id/task_id FK`, `type`, `title`, `body`, `data jsonb`, `read_at nullable`, `created_at`; recipient/read index; event/recipient dedup proposed. |
| `push_subscriptions` | `id uuid PK`, `user_id FK`, `endpoint text UNIQUE`, `p256dh text`, `auth text`, timestamps, optional disabled/last failure fields; authorized owner only, retire invalid subscriptions, handle shared devices explicitly. Do not expose subscription details to other members. |
| `job_execution_logs` | `id uuid PK`, `job_name`, `idempotency_key`, optional `session_id FK`, `status`, `started_at`, `finished_at`, optional safe `error_summary`/metadata, timestamps; uniqueness/attempt semantics to finalize. |

## Invariants and concurrency
- Participant capacity is cross-row and cannot be guaranteed by a plain CHECK constraint. Lock session row (or equivalent transaction-level coordination), compute confirmed count, insert/withdraw/promote and commit atomically. Unique active member index and request idempotency prevent duplicate signups. Assign stable queue order under same lock. Test concurrent last-place claims with actual test PostgreSQL, not SQLite alone.
- Confirmed bookings require end > start. Do not overwrite confirmed facts until venue confirmation. Replacement and task outcome atomically update state. Unique active booking partial index is mandatory. Cancellation and replacement must not race.
- FastAPI provisions on the first authenticated request with INSERT ON CONFLICT DO NOTHING. No unmanaged deletion of auth users with dependent history; determine retention/soft deletion policy. Migration uses dedicated role and avoids auth schema mutation.
- Job dedup/attempt keys and active task uniqueness must support retries without suppressing legitimate later evaluations. Keep payload/result typed at service layer. Don't store secrets or JWTs in JSON columns.
- Define index/FK on relevant filters. No payment tables for MVP. Changes to the domain-table baseline still require review. The M2 revision metadata below supports the approved stale-update requirement.

## Implemented M2 storage

Revision `0003_matchday` adds football_sessions, participants and the narrow registration_versions table. A unique current flag identifies the manually prepared match independently of the future weekly scheduler. Use confirmed_start when present, otherwise proposed_start on an open, unconfirmed session. Booking workflow tables are deferred.

Active participants with seats 1–21 are confirmed. Unique (session_id, seat) makes a 22nd confirmed place impossible. Active rows without seats are waiting. Sequence-backed queue_order records allocation order, and withdrawals retain the original row. One active self per session and sponsor is enforced by a partial unique index. A session row lock coordinates all seat changes.

registration_versions stores one revision and last request digest per session and sponsor. This survives withdrawal of the entire party, avoids stale writes across tabs and lets different sponsors submit concurrently without falsely invalidating each other's edits.

## M3 migration 0004_booking_tasks

Manual slot alternatives are immutable. One open contact task and one active confirmed booking per session are enforced by partial unique indexes. A task references its requested candidate, prior booking, assignee and result booking. Finalization uses the same session row lock as registration. The transaction replaces or cancels the prior booking, writes the new booking where applicable, updates the M2 Matchday projection, and closes the task. The booking_events view exposes one immutable completion event per completed task with both booking IDs for M5 delivery. Participants are never rewritten. Existing M2 proposed and confirmed slot facts are carried forward during migration.
