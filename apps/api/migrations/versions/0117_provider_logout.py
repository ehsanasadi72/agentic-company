"""Persist provider session bindings and durable signed logout fences."""
from alembic import op
import sqlalchemy as sa

revision = "0117_provider_logout"
down_revision = "service_identity"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("security_sessions", sa.Column("provider_sid_sha256", sa.String(64), nullable=True))
    op.add_column("security_sessions", sa.Column("identity_issued_at", sa.BigInteger(), nullable=True))
    op.create_index("ix_security_sessions_provider_sid", "security_sessions", ["issuer", "provider_sid_sha256"])
    op.create_table("identity_provider_logout_fences",
        sa.Column("target_sha256", sa.String(64), primary_key=True),
        sa.Column("revoked_through", sa.BigInteger(), nullable=False))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM identity_provider_logout_fences LIMIT 1")).first():
        raise RuntimeError("Cannot discard recorded provider logout fences")
    op.drop_table("identity_provider_logout_fences")
    op.drop_index("ix_security_sessions_provider_sid", table_name="security_sessions")
    with op.batch_alter_table("security_sessions") as batch:
        batch.drop_column("identity_issued_at")
        batch.drop_column("provider_sid_sha256")
