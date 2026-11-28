# State machines — baseline and proposed transition contract

Enums below are the previously discussed baseline; detailed transition mechanics are proposed where not explicitly agreed. Do not add statuses without a decision. Derive UI flags (e.g. time changed, pending work, number/time match) from facts/events, not parallel persisted session states.

## football_sessions
SEARCHING -> REGISTRATION_OPEN (suitable candidate selected/proposed; actual booking not required yet) -> BOOKED (venue confirms) -> IN_PROGRESS -> COMPLETED. SEARCHING, REGISTRATION_OPEN or BOOKED may become CANCELLED when the activity is explicitly cancelled; for an active booking, do not claim venue cancellation until confirmed. IN_PROGRESS/COMPLETED timing automation vs manual trigger open. BOOKED remains BOOKED while extend/reduce/change/cancel task pending or failed; actual booking unchanged. Time change notification is an event, not a lifecycle state. Whether registration closes at kickoff is proposed; resolve before implementing time-based automatic transitions. No forced re-registration on time change.

## participants
CONFIRMED, WAITLISTED, WITHDRAWN. Join/add guest: CONFIRMED if capacity available, otherwise WAITLISTED in FIFO order. WITHDRAWN from either active state by authorized actor. On confirmed withdrawal, promote earliest still-waiting entry(s) up to capacity within same transaction. Preserve sponsor ownership for remaining guests. Rejoin behavior proposed: reuse or create history row with fresh queue order; must not violate uniqueness. Owner must confirm desired history/rejoin policy. No automatic promotion after session no longer accepts registrations without a policy. Concurrent writes serialized by session lock. Notifications only after commit.

## field_bookings
CONFIRMED -> REPLACED / CANCELLED. A candidate never appears here until confirmed by venue. For confirmed replacement, mark old REPLACED and insert new CONFIRMED in one transaction (or agreed audited update pattern); unique active booking per session. A failed or pending task does not change actual booking. Cancellation success changes actual booking and session state coherently. Cancellation failure preserves facts. Handle repeated result submission idempotently.

## booking_candidates
AVAILABLE -> SELECTED / UNAVAILABLE / SUPERSEDED. `available_until` is staleness guidance, not venue hold. Before booking, revalidate according to freshness policy (open); selection never means confirmation. Equal suitable slots shown for Admin choice. Keep actual booking separate.

## booking_tasks
Types BOOK, EXTEND, REDUCE, CHANGE_SLOT, CANCEL, SELECT_SLOT, REVIEW_REQUIRED.
Statuses PENDING_ASSIGNMENT -> ASSIGNED -> IN_PROGRESS -> COMPLETED or FAILED. CANCELLED represents obsolete/explicitly withdrawn work; must not cancel venue automatically. Admin can assign/reassign before action begins. Reassignment of in-progress work requires owner-confirmed safe policy. Failed retry: proposed new attempt or explicit reassignment with history; no silent duplicate phone task. “Still cannot contact” can remain IN_PROGRESS with attempt metadata and next action. Task completion requires actor authorization, expected status, evidence/outcome and current booking/session version check. Admin performs tasks personally if assigned; no arbitrary actors.

## Decision events
- session created; candidate found/selected; booking confirmed/changed/cancelled; participant joined/withdrawn/promoted; task created/assigned/outcome; membership approved/rejected/suspended; cron started/succeeded/failed.
- Wednesday Review runs independent of normal optimization and is deduplicated per session/week. Avoid conflicting tasks for the same actual booking (e.g. cancel and extend). Proposed transaction locks and deterministic dedup keys; exact keys defined during implementation. Do not cancel an in-flight phone action without safe human coordination.
