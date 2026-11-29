"""Assign opaque IDs to existing browser sessions without changing their lifetime."""

from uuid import uuid4

from alembic import op
import sqlalchemy as sa

revision = "browser_session_inventory"
down_revision = "security_audit_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("security_sessions", sa.Column("public_id", sa.String(36)))
    op.add_column("security_sessions", sa.Column("created_at", sa.BigInteger()))
    sessions = sa.table(
        "security_sessions", sa.column("token_hash", sa.String(64)), sa.column("public_id", sa.String(36)),
    )
    bind = op.get_bind()
    after = ""
    while keys := bind.scalars(
        sa.select(sessions.c.token_hash).where(sessions.c.token_hash > after)
        .order_by(sessions.c.token_hash).limit(1000)
    ).all():
        bind.execute(
            sessions.update().where(sessions.c.token_hash == sa.bindparam("session_key"))
            .values(public_id=sa.bindparam("session_id")),
            [{"session_key": key, "session_id": str(uuid4())} for key in keys],
        )
        after = keys[-1]
    with op.batch_alter_table("security_sessions") as batch:
        batch.alter_column("public_id", existing_type=sa.String(36), nullable=False)
    op.create_index("ix_security_sessions_public_id", "security_sessions", ["public_id"], unique=True)
    op.create_index("ix_security_sessions_owner", "security_sessions", ["issuer", "subject", "public_id"])


def downgrade() -> None:
    op.drop_index("ix_security_sessions_owner", table_name="security_sessions")
    op.drop_index("ix_security_sessions_public_id", table_name="security_sessions")
    with op.batch_alter_table("security_sessions") as batch:
        batch.drop_column("created_at")
        batch.drop_column("public_id")
