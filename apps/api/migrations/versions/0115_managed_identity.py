"""Versioned managed viewer policies, expiring leases and explicit revocation."""
from alembic import op
import sqlalchemy as sa

revision = "managed_identity"
down_revision = "agent_test_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("identity_policy_revisions",
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("rules_json", sa.Text(), nullable=False),
        sa.Column("proposal_sha256", sa.String(64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("activated_by", sa.String(64), nullable=False),
        sa.Column("activated_at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("version >= 1", name="ck_identity_policy_version"))
    op.create_table("identity_observations",
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("issued_at", sa.BigInteger(), nullable=False),
        sa.Column("claims_sha256", sa.String(64), nullable=False),
        sa.Column("conflicted", sa.Boolean(), nullable=False))
    op.create_table("identity_managed_memberships",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("principal_id", sa.String(64), sa.ForeignKey("identity_observations.principal_id"), primary_key=True),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("block_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("role", sa.String(24), nullable=False),
        sa.Column("session_hash", sa.String(64), nullable=False),
        sa.Column("observed_at", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "policy_version"],
            ["identity_policy_revisions.workspace_id", "identity_policy_revisions.version"],
            name="fk_managed_membership_policy"),
        sa.CheckConstraint("role = 'viewer'", name="ck_managed_membership_viewer"),
        sa.CheckConstraint("expires_at > observed_at", name="ck_managed_membership_lease"))
    op.create_index("ix_managed_membership_principal", "identity_managed_memberships", ["principal_id", "expires_at"])
    op.create_table("identity_managed_blocks",
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("blocked", sa.Boolean(), nullable=False),
        sa.Column("changed_by", sa.String(64), nullable=False),
        sa.Column("changed_at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("version >= 1", name="ck_identity_block_version"))


def downgrade() -> None:
    revisions = sa.table("identity_policy_revisions", sa.column("workspace_id"))
    blocks = sa.table("identity_managed_blocks", sa.column("workspace_id"))
    if any(op.get_bind().scalar(sa.select(sa.func.count()).select_from(table)) for table in (revisions, blocks)):
        raise RuntimeError("Cannot discard recorded identity policy or revocation history")
    for table in ("identity_managed_memberships", "identity_managed_blocks",
                  "identity_observations", "identity_policy_revisions"):
        op.drop_table(table)
