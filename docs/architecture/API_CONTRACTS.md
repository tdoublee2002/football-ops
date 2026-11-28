# API contracts — proposal for review

M0 implements `GET /health` and `GET /ready`. M1 implements GET and PATCH /api/v1/me, GET /api/v1/admin/members and PATCH /api/v1/admin/members/{id}. Member responses carry id, display_name, membership_status, role and is_avatar. Edits to the last approved admin that would remove that privilege return 409. The following endpoint inventory is a proposed contract, not an implemented API or confirmed exact paths (except existing health and previously proposed internal paths). Finalize request/response schemas per milestone before coding. Use OpenAPI generated TS types. IDs UUID, timestamps ISO 8601 with offset; dates `YYYY-MM-DD`; error body stable machine code and user-friendly message. Use bearer Supabase access token for user routes; never accept actor ID from body. Authorize resource ownership and role. `401` invalid auth; `403` authenticated but insufficient permission; `404` missing/inaccessible as appropriate; `409` stale state/duplicate conflict; `422` validation; don't leak private data.

| Method/path | Actor | Purpose |
|---|---|---|
| GET /health | public | existing liveness; no secrets |
| GET /ready | public | 200 when the runtime connection executes SELECT 1, otherwise 503 with generic detail |
| GET /api/v1/me | authenticated | provision/read own membership; pending access only to permitted own status |
| PATCH /api/v1/me | approved | display name |
| GET /api/v1/sessions/current | approved | current session, proposed and actual booking, counts, own status, allowed actions |
| GET /api/v1/sessions/{id}/participants | approved | roster & waitlist; minimal personal data |
| POST /api/v1/sessions/{id}/participants/join | approved | join self, transactionally |
| POST /api/v1/sessions/{id}/guests | approved | add named guest(s) with sponsor inferred from JWT |
| POST /api/v1/sessions/{id}/participants/withdraw | approved | own entry and explicitly selected sponsored guests; do not remove others |
| GET /api/v1/notifications | approved | current user only |
| PATCH /api/v1/notifications/{id}/read | recipient | mark read |
| POST /api/v1/notifications/read-all | approved | mark own notifications read |
| GET /api/v1/admin/overview | admin | actionable summary |
| GET /api/v1/admin/members | admin | member approvals and roles |
| PATCH /api/v1/admin/members/{id} | admin | approved membership/role/avatar change; prevent unsafe self-demotion/last-admin loss by reviewed policy |
| GET /api/v1/admin/sessions/{id}/bookings | admin | actual booking, candidate list, review info |
| POST /api/v1/admin/sessions/{id}/candidates/{candidate_id}/select | admin | select candidate; NOT confirm booking |
| POST /api/v1/admin/sessions/{id}/review-decision | admin | keep/reduce/proceed per business phase |
| GET /api/v1/admin/tasks | admin | task list |
| POST /api/v1/admin/tasks/{id}/assign | admin | assign eligible approved avatar/admin |
| GET /api/v1/tasks/mine | approved avatar/admin | own tasks |
| GET /api/v1/tasks/{id} | assignee/admin | details; other avatars forbidden |
| POST /api/v1/tasks/{id}/start | assignee/admin | expected status -> IN_PROGRESS |
| POST /api/v1/tasks/{id}/result | assignee/admin | success/failure/retry; confirmed details and notes; update actual booking only on valid venue-confirmed success |
| POST /api/v1/push-subscriptions | approved admin/avatar | register own validated endpoint/keys |
| DELETE /api/v1/push-subscriptions/{id} | owner | unsubscribe |
| POST /internal/jobs/weekly-initialization | scheduler | idempotent next-session initialization |
| POST /internal/jobs/availability-check | scheduler | conditional availability processing |
| POST /internal/jobs/daily-review | scheduler | evaluate post-booking state |
| POST /internal/jobs/wednesday-review | scheduler | critical review independently |

## Payload requirements (proposed)
- Current session: `{id,status,proposed_slot,confirmed_booking,confirmed_count,waitlist_count,max_players,my_participation,allowed_actions,changed_since?,review_at,cancellation_cutoff_at}`; nullable where unavailable. Never present proposed time as confirmed. Change event old/new details.
- Join and guest mutations return authoritative participant status and counts; use idempotency token for duplicate POST if needed, with payload consistency check. Withdraw request includes own withdrawal intent plus explicitly chosen sponsored IDs; verify all ownership and do atomic change. No client-provided counts or queue positions.
- Task assign/start/result include expected revision/status; server verifies actor/eligibility/current facts. Successful phone booking must include actual confirmed field/time if applicable; cancellation has explicit outcome. If result differs from requested time, policy for accepting it is open; don't silently accept mismatch. Failed outcomes preserve current booking. Retry does not falsely mark success.
- Internal endpoints use `X-Cron-Secret`, not user auth. Return meaningful status and safe execution ID; distinguish accepted vs completed when async; record actual job result. Don't rely solely on cron SQL status. Constant-time compare, reject missing/empty config, no secret in logs. Define retry/idempotency strategy before activation.
- Share text may be rendered client-side from current authorized data and current app URL; no need for Messenger API.
