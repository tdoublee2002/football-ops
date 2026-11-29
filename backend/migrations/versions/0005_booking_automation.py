"""Session-scoped automation state, durable events and job receipts."""

from alembic import op

revision = "0005_booking_automation"
down_revision = "0004_booking_tasks"


def upgrade():
    op.execute("""
    ALTER TABLE football_ops.football_sessions
      ADD COLUMN week_key date UNIQUE CHECK(extract(isodow from week_key)=6),
      ADD COLUMN recommendation jsonb, ADD COLUMN keep_key text,
      ADD COLUMN reviewed_at timestamptz, ADD COLUMN critical_booking uuid;
    ALTER TABLE football_ops.booking_candidates ADD COLUMN available_until timestamptz;
    ALTER TABLE football_ops.booking_tasks
      DROP CONSTRAINT booking_tasks_status_check,
      ADD CHECK(status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS',
                        'COMPLETED','FAILED','CANCELLED')),
      ADD COLUMN decision_key text, ADD COLUMN review_reason text,
      ADD COLUMN offer jsonb, ADD COLUMN offer_state text;
    CREATE TABLE football_ops.automation_events (
      session_id uuid NOT NULL REFERENCES football_ops.football_sessions,
      event_key text NOT NULL, kind text NOT NULL, audience text NOT NULL,
      details jsonb NOT NULL, created_at timestamptz NOT NULL,
      PRIMARY KEY(session_id,event_key));
    CREATE TABLE football_ops.job_execution_logs (
      job text NOT NULL, run_key timestamptz NOT NULL, status text NOT NULL,
      attempts int NOT NULL DEFAULT 0, started_at timestamptz, finished_at timestamptz,
      error_summary text, PRIMARY KEY(job,run_key));
    GRANT SELECT,INSERT,UPDATE ON football_ops.job_execution_logs TO api_runtime;
    GRANT SELECT,INSERT ON football_ops.automation_events TO api_runtime;
    GRANT INSERT,UPDATE(week_key,recommendation,keep_key,reviewed_at,critical_booking)
      ON football_ops.football_sessions TO api_runtime;
    GRANT UPDATE(available_until) ON football_ops.booking_candidates TO api_runtime;
    GRANT UPDATE(decision_key,review_reason,offer,offer_state)
      ON football_ops.booking_tasks TO api_runtime
    """)


def downgrade():
    op.execute("""
    ALTER TABLE football_ops.booking_tasks DROP CONSTRAINT booking_tasks_status_check,
      ADD CHECK(status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS','COMPLETED','FAILED'));
    REVOKE INSERT ON football_ops.football_sessions FROM api_runtime;
    DROP TABLE football_ops.job_execution_logs,football_ops.automation_events;
    ALTER TABLE football_ops.booking_tasks DROP COLUMN decision_key,DROP COLUMN review_reason,
      DROP COLUMN offer,DROP COLUMN offer_state;
    ALTER TABLE football_ops.booking_candidates DROP COLUMN available_until;
    ALTER TABLE football_ops.football_sessions DROP COLUMN week_key,DROP COLUMN recommendation,
      DROP COLUMN keep_key,DROP COLUMN reviewed_at,DROP COLUMN critical_booking
    """)
