-- Run with psql as the private schema owner after independently verifying the UUID.
-- The user must have signed in and visited the API once.
\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(46001, 1);
UPDATE football_ops.users
SET role = 'ADMIN', membership_status = 'APPROVED'
WHERE id = :'verified_uuid'::uuid
  AND role = 'PLAYER' AND membership_status = 'PENDING'
  AND NOT EXISTS (
      SELECT 1 FROM football_ops.users WHERE role = 'ADMIN' AND membership_status = 'APPROVED'
  )
RETURNING id, role, membership_status;
COMMIT;
