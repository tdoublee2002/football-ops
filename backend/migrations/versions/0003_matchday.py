"""Prepared sessions, individual participants and per-sponsor revision control."""

from alembic import op

revision = "0003_matchday"
down_revision = "0002_members"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE football_ops.football_sessions (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            current_match boolean NOT NULL DEFAULT false,
            status text NOT NULL CHECK(status IN ('SEARCHING','REGISTRATION_OPEN','BOOKED',
                                                  'IN_PROGRESS','COMPLETED','CANCELLED')),
            venue text NOT NULL, field text NOT NULL,
            proposed_start timestamptz CHECK (isfinite(proposed_start)),
            confirmed_start timestamptz CHECK (isfinite(confirmed_start)),
            duration_minutes integer CHECK(duration_minutes > 0)
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX one_current_match ON football_ops.football_sessions "
        "(current_match) WHERE current_match"
    )
    op.execute("""
        CREATE TABLE football_ops.participants (
            id uuid PRIMARY KEY,
            session_id uuid NOT NULL REFERENCES football_ops.football_sessions,
            responsible_id uuid NOT NULL REFERENCES football_ops.users,
            is_self boolean NOT NULL,
            name varchar(80) NOT NULL CHECK (btrim(name) <> ''),
            queue_order bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
            seat smallint CHECK (seat BETWEEN 1 AND 21),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            withdrawn_at timestamptz,
            CHECK (withdrawn_at IS NULL OR seat IS NULL),
            UNIQUE(session_id, seat)
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX active_self ON football_ops.participants "
        "(session_id,responsible_id) WHERE is_self AND withdrawn_at IS NULL"
    )
    op.execute(
        "CREATE INDEX active_queue ON football_ops.participants "
        "(session_id,queue_order) WHERE withdrawn_at IS NULL"
    )
    op.execute("""
        CREATE TABLE football_ops.registration_versions (
            session_id uuid REFERENCES football_ops.football_sessions,
            responsible_id uuid REFERENCES football_ops.users,
            revision bigint NOT NULL CHECK(revision > 0), last_digest text NOT NULL,
            PRIMARY KEY(session_id,responsible_id)
        )
    """)
    op.execute(
        "GRANT SELECT, UPDATE(current_match) ON football_ops.football_sessions TO api_runtime"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE(name,seat,withdrawn_at) "
        "ON football_ops.participants TO api_runtime"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE(revision,last_digest) "
        "ON football_ops.registration_versions TO api_runtime"
    )


def downgrade() -> None:
    op.execute(
        "DROP TABLE football_ops.registration_versions, football_ops.participants, "
        "football_ops.football_sessions"
    )
