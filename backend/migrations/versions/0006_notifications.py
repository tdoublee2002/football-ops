"""Personal notification inbox and durable per-installation deliveries."""

from alembic import op

revision = "0006_notifications"
down_revision = "0005_booking_automation"


def upgrade():
    op.execute("""
    CREATE TABLE football_ops.notification_receipts (
        source text PRIMARY KEY, created_at timestamptz NOT NULL);
    CREATE TABLE football_ops.notifications (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        source text NOT NULL REFERENCES football_ops.notification_receipts,
        recipient uuid NOT NULL REFERENCES football_ops.users,
        kind text NOT NULL, audience text NOT NULL,
        title text NOT NULL, message text NOT NULL,
        session_id uuid REFERENCES football_ops.football_sessions,
        task_id uuid REFERENCES football_ops.booking_tasks, subject_id uuid,
        decision_key text, urgent boolean NOT NULL, created_at timestamptz NOT NULL,
        expires_at timestamptz NOT NULL, read_at timestamptz, UNIQUE(source,recipient));
    CREATE INDEX inbox_order ON football_ops.notifications(recipient,created_at DESC,id DESC);
    CREATE INDEX inbox_retention ON football_ops.notifications(created_at);
    CREATE TABLE football_ops.push_subscriptions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        owner_id uuid NOT NULL REFERENCES football_ops.users,
        installation uuid NOT NULL, endpoint text NOT NULL,
        p256dh text NOT NULL, auth text NOT NULL,
        active boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(), accepted_at timestamptz);
    CREATE UNIQUE INDEX active_endpoint ON football_ops.push_subscriptions(endpoint)
      WHERE active;
    CREATE UNIQUE INDEX active_install ON football_ops.push_subscriptions(installation)
      WHERE active;
    CREATE TABLE football_ops.push_deliveries (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        notification_id bigint NOT NULL REFERENCES football_ops.notifications ON DELETE CASCADE,
        subscription_id uuid NOT NULL REFERENCES football_ops.push_subscriptions,
        due_at timestamptz NOT NULL, initial_at timestamptz, attempts int NOT NULL DEFAULT 0
          CHECK(attempts BETWEEN 0 AND 4), state text NOT NULL DEFAULT 'queued'
          CHECK(state IN ('queued','sending','accepted','stopped','failed')),
        UNIQUE(notification_id,subscription_id));
    CREATE INDEX push_due ON football_ops.push_deliveries(due_at,id)
      WHERE state IN ('queued','sending');
    CREATE TABLE football_ops.push_attempts (
        delivery_id bigint NOT NULL REFERENCES football_ops.push_deliveries ON DELETE CASCADE,
        attempt int NOT NULL, started_at timestamptz NOT NULL, outcome text NOT NULL,
        PRIMARY KEY(delivery_id,attempt));
    GRANT SELECT,INSERT ON football_ops.notification_receipts TO api_runtime;
    GRANT SELECT,INSERT,DELETE,UPDATE(read_at) ON football_ops.notifications TO api_runtime;
    GRANT SELECT,INSERT,UPDATE(active,updated_at,accepted_at)
      ON football_ops.push_subscriptions TO api_runtime;
    GRANT SELECT,INSERT,UPDATE(due_at,initial_at,attempts,state)
      ON football_ops.push_deliveries TO api_runtime;
    GRANT SELECT,INSERT,UPDATE(outcome) ON football_ops.push_attempts TO api_runtime
    """)


def downgrade():
    op.execute("""DROP TABLE football_ops.push_attempts,football_ops.push_deliveries,
    football_ops.push_subscriptions,football_ops.notifications,football_ops.notification_receipts""")
