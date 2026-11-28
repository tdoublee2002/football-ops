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
| GET /api/v1/sessions/{id}/my-registration | approved | actor's revision and active participants |
| PUT /api/v1/sessions/{id}/my-registration | approved | reconcile one complete desired party atomically |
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
- Implemented current session returns null or a coherent snapshot with session facts, effective kickoff, registration_open, confirmed-first roster and the actor's registration. Waiting positions are one-based.
- PUT accepts `{revision, attending, guests: [{id, name}]}`. Generate each new guest UUID once. Preserve IDs on rename; omit entries to withdraw. The response is the authoritative match snapshot. An exact replay of the most recently accepted request while registration is open returns the current snapshot. A conflicting stale revision gives 409 `stale_registration`. Other 409 details are `registration_closed` and `guest_identifier_unavailable`. An invalid entry rolls back the entire party. Reopen from fresh state before resubmitting a conflicted edit.
- Task assign/start/result include expected revision/status; server verifies actor/eligibility/current facts. Successful phone booking must include actual confirmed field/time if applicable; cancellation has explicit outcome. If result differs from requested time, policy for accepting it is open; don't silently accept mismatch. Failed outcomes preserve current booking. Retry does not falsely mark success.
- Internal endpoints use `X-Cron-Secret`, not user auth. Return meaningful status and safe execution ID; distinguish accepted vs completed when async; record actual job result. Don't rely solely on cron SQL status. Constant-time compare, reject missing/empty config, no secret in logs. Define retry/idempotency strategy before activation.
- Share text may be rendered client-side from current authorized data and current app URL; no need for Messenger API.

## Implemented M3 manual booking API

Under /api/v1/booking, GET /current returns the current session, booking and tasks. Admins receive all tasks, future candidate alternatives, possible assignees and the pending-member count. Approved avatars receive their assignments. A player is forbidden. A null result means no current session.

Admin POST /{sid}/candidates adds an operator-observed slot (Bangkok local time is converted to a timezone-aware instant by the form). POST /{sid}/tasks selects a candidate and creates contact work against the expected prior booking ID. An explicit null candidate requests cancellation of an existing booking. POST /{sid}/tasks/{tid} accepts assign, start, unreachable, failed or confirmed with an expected revision. Only an admin assigns and only the currently eligible assignee starts or reports. A confirmed response attests to the exact displayed slot, or to cancellation. For a different field/time, the assignee must separately confirm release of the old booking. A mismatch is left for human review. Refresh after a conflict. The earlier endpoint inventory is a design sketch.
