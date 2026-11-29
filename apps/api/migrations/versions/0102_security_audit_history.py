"""Index audit history in workspace order."""

from alembic import op
import sqlalchemy as sa

revision = "security_audit_history"
down_revision = "model_compatibility"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_security_audit_workspace_history", "security_audit_events",
                    ["workspace_id", sa.text("created_at DESC"), "id"])


def downgrade():
    op.drop_index("ix_security_audit_workspace_history", table_name="security_audit_events")
