"""Application membership keyed to a verified Supabase identity."""

from alembic import op

revision = "0002_members"
down_revision = "0001_baseline"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE football_ops.users (
            id uuid PRIMARY KEY REFERENCES auth.users(id),
            display_name varchar(80) NOT NULL DEFAULT 'สมาชิก' CHECK (btrim(display_name) <> ''),
            role text NOT NULL DEFAULT 'PLAYER' CHECK (role IN ('PLAYER', 'ADMIN')),
            membership_status text NOT NULL DEFAULT 'PENDING'
                CHECK (membership_status IN ('PENDING','APPROVED','REJECTED','SUSPENDED')),
            is_avatar boolean NOT NULL DEFAULT false
        )
    """)
    op.execute(
        "GRANT SELECT, INSERT (id,display_name), UPDATE "
        "(display_name,role,membership_status,is_avatar) ON football_ops.users TO api_runtime"
    )


def downgrade() -> None:
    op.execute("DROP TABLE football_ops.users")
