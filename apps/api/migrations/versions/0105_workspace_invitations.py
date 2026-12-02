"""Store finite OIDC workspace invitations without storing bearer tokens."""

from alembic import op
import sqlalchemy as sa

revision = "workspace_invitations"
down_revision = "native_work_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "security_workspace_invitations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("issuer", sa.String(500), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("principal_id", sa.String(64), nullable=False),
        sa.Column("role", sa.String(24), nullable=False),
        sa.Column("creator_subject", sa.String(255), nullable=False),
        sa.Column("creator_principal_id", sa.String(64), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.Column("accepted_at", sa.BigInteger()),
        sa.Column("revoked_at", sa.BigInteger()),
        sa.UniqueConstraint("workspace_id", "creator_principal_id", "request_id",
                            name="uq_workspace_invitation_request"),
        sa.CheckConstraint("role IN ('viewer', 'editor', 'reviewer', 'admin')",
                           name="ck_workspace_invitation_role"),
        sa.CheckConstraint("expires_at > created_at", name="ck_workspace_invitation_expiry"),
        sa.CheckConstraint("accepted_at IS NULL OR revoked_at IS NULL",
                           name="ck_workspace_invitation_terminal"),
    )
    op.create_index("ix_workspace_invitation_history", "security_workspace_invitations",
                    ["workspace_id", sa.text("created_at DESC"), "id"])
    op.create_index("ix_workspace_invitation_target", "security_workspace_invitations",
                    ["workspace_id", "principal_id"])


def downgrade() -> None:
    invitations = sa.table("security_workspace_invitations", sa.column("id", sa.String(36)))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(invitations)):
        raise RuntimeError("Cannot discard recorded workspace invitations")
    op.drop_table("security_workspace_invitations")
