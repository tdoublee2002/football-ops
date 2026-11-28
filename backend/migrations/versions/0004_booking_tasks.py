"""Human-confirmed bookings and contact tasks."""

from alembic import op

revision = "0004_booking_tasks"
down_revision = "0003_matchday"


def upgrade():
    op.execute("""
        CREATE TABLE football_ops.booking_candidates (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            session_id uuid NOT NULL REFERENCES football_ops.football_sessions,
            field text NOT NULL, start_at timestamptz NOT NULL,
            minutes integer NOT NULL CHECK (minutes > 0),
            UNIQUE(session_id,field,start_at,minutes)
        );
        CREATE TABLE football_ops.field_bookings (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            session_id uuid NOT NULL REFERENCES football_ops.football_sessions,
            field text NOT NULL, start_at timestamptz NOT NULL,
            minutes integer NOT NULL CHECK (minutes > 0),
            status text NOT NULL CHECK(status IN ('CONFIRMED','REPLACED','CANCELLED'))
        );
        CREATE UNIQUE INDEX active_field_booking ON football_ops.field_bookings(session_id)
            WHERE status='CONFIRMED';
        INSERT INTO football_ops.field_bookings(session_id,field,start_at,minutes,status)
            SELECT id,field,confirmed_start,duration_minutes,'CONFIRMED'
            FROM football_ops.football_sessions WHERE confirmed_start IS NOT NULL
            AND status <> 'CANCELLED';
        INSERT INTO football_ops.booking_candidates(session_id,field,start_at,minutes)
            SELECT id,field,proposed_start,duration_minutes FROM football_ops.football_sessions
            WHERE proposed_start IS NOT NULL AND duration_minutes IS NOT NULL;
        CREATE TABLE football_ops.booking_tasks (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            session_id uuid NOT NULL REFERENCES football_ops.football_sessions,
            kind text NOT NULL CHECK(kind IN ('BOOK','EXTEND','REDUCE','CHANGE_SLOT','CANCEL')),
            candidate_id uuid REFERENCES football_ops.booking_candidates,
            prior_booking uuid REFERENCES football_ops.field_bookings,
            status text NOT NULL DEFAULT 'PENDING_ASSIGNMENT'
                CHECK(status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS',
                      'COMPLETED','FAILED')),
            assignee uuid REFERENCES football_ops.users, revision integer NOT NULL DEFAULT 0,
            created_at timestamptz NOT NULL DEFAULT now(),
            note text NOT NULL DEFAULT '',
            result_booking uuid REFERENCES football_ops.field_bookings,
            finished_at timestamptz
        );
        CREATE UNIQUE INDEX active_contact_task ON football_ops.booking_tasks(session_id)
            WHERE status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS');
        CREATE VIEW football_ops.booking_events AS
            SELECT id AS event_id, session_id, kind, prior_booking, result_booking, finished_at
            FROM football_ops.booking_tasks WHERE status='COMPLETED';
        GRANT SELECT ON football_ops.booking_events TO api_runtime;
        GRANT SELECT,INSERT ON football_ops.booking_candidates TO api_runtime;
        GRANT SELECT,INSERT,UPDATE(status) ON football_ops.field_bookings TO api_runtime;
        GRANT SELECT,INSERT,UPDATE(status,assignee,revision,note,result_booking,finished_at)
            ON football_ops.booking_tasks TO api_runtime;
        GRANT UPDATE(status,field,confirmed_start,proposed_start,duration_minutes)
            ON football_ops.football_sessions TO api_runtime
    """)


def downgrade():
    op.execute("""
        REVOKE UPDATE(status,field,confirmed_start,proposed_start,duration_minutes)
            ON football_ops.football_sessions FROM api_runtime;
        DROP VIEW football_ops.booking_events;
        DROP TABLE football_ops.booking_tasks, football_ops.field_bookings,
            football_ops.booking_candidates
    """)
