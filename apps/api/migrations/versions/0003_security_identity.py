"""OIDC sessions, workspace memberships and security decisions."""

from alembic import op
import sqlalchemy as sa

revision = "phase5_identity"
down_revision = "d15fdacd75e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("security_login_flows",
        sa.Column("state_hash", sa.String(64), primary_key=True),
        sa.Column("browser_hash", sa.String(64), nullable=False),
        sa.Column("nonce", sa.String(128), nullable=False),
        sa.Column("verifier", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False))
    op.create_index("ix_security_login_flows_expires_at", "security_login_flows", ["expires_at"])
    op.create_table("security_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("issuer", sa.String(500), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("csrf_token", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False))
    op.create_index("ix_security_sessions_expires_at", "security_sessions", ["expires_at"])
    op.create_table("security_workspace_members",
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("role", sa.String(24), nullable=False))
    op.create_table("security_audit_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("principal_id", sa.String(64), nullable=True),
        sa.Column("target_principal_id", sa.String(64), nullable=True),
        sa.Column("target_role", sa.String(24), nullable=True),
        sa.Column("bindings_json", sa.Text(), nullable=False),
        sa.Column("workspace_id", sa.String(36), nullable=True),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("route", sa.String(240), nullable=False),
        sa.Column("method", sa.String(8), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.BigInteger(), nullable=False))
    for column in ("request_id", "workspace_id", "created_at"):
        op.create_index(f"ix_security_audit_events_{column}", "security_audit_events", [column])
    op.create_table("security_rate_limits",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("bucket", sa.BigInteger(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False))
    op.create_index("ix_security_rate_limits_bucket", "security_rate_limits", ["bucket"])


def downgrade() -> None:
    for table in ("security_rate_limits", "security_audit_events", "security_workspace_members",
                  "security_sessions", "security_login_flows"):
        op.drop_table(table)
