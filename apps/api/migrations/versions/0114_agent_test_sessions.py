"""Pin a private synthetic test conversation to its Agent profile revision."""
from alembic import op
import sqlalchemy as sa

revision = "agent_test_sessions"
down_revision = "knowledge_import_replacement"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("test_agent_version", sa.Integer(), nullable=True))


def downgrade() -> None:
    conversations = sa.table("conversations", sa.column("test_agent_version", sa.Integer()))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(conversations).where(
            conversations.c.test_agent_version.is_not(None))):
        raise RuntimeError("Cannot remove Agent test scope from existing conversations")
    op.drop_column("conversations", "test_agent_version")
