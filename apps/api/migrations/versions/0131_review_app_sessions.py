"""Share bounded review App transport sessions without storing bearer IDs."""
from alembic import op
import sqlalchemy as sa

revision = "0131_review_app_sessions"
down_revision = "0130_memory_proposals"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("mcp_review_app_sessions",
        sa.Column("token_sha256", sa.String(64), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("scope_sha256", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.Column("initialized", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_review_app_session_workspace"))
    op.create_index("ix_mcp_review_app_sessions_workspace_id", "mcp_review_app_sessions", ["workspace_id"])


def downgrade():
    # Transport sessions are ephemeral. Downgrade explicitly invalidates them;
    # neither review decisions nor native proposal records are touched.
    op.drop_index("ix_mcp_review_app_sessions_workspace_id", table_name="mcp_review_app_sessions")
    op.drop_table("mcp_review_app_sessions")
