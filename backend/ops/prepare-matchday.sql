-- Run as schema owner in an explicitly selected internal/test database.
-- A second execution is a no-op. A different current match requires an operator decision.
INSERT INTO football_ops.football_sessions
    (id,current_match,status,venue,field,proposed_start,duration_minutes)
VALUES ('03000000-0000-4000-8000-000000000001',true,'REGISTRATION_OPEN',
        'Polo Football Park','POLO 1',
        ((date_trunc('week', now() AT TIME ZONE 'Asia/Bangkok') + interval '12 days 13 hours')
         AT TIME ZONE 'Asia/Bangkok'), 90)
ON CONFLICT (id) DO NOTHING;
