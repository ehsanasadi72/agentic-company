"""Record explicit internal read-tool grants and completed invocations."""
from alembic import op
import sqlalchemy as sa

revision = "scoped_read_tools"
down_revision = "grounded_response"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("tool_grants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("tool_key", sa.String(80), nullable=False),
        sa.Column("tool_version", sa.Integer(), nullable=False),
        sa.Column("scope_json", sa.Text(), nullable=False),
        sa.Column("max_calls", sa.Integer(), nullable=False),
        sa.Column("used_calls", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("granted_by_principal_id", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_tool_grant_scope_id"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_tool_grant_request"),
        sa.ForeignKeyConstraint(["workspace_id", "agent_id"],
                                ["organization_agents.workspace_id", "organization_agents.id"],
                                name="fk_tool_grant_agent_scope"),
        sa.CheckConstraint("max_calls >= 1 AND max_calls <= 20 AND used_calls >= 0 AND used_calls <= max_calls",
                           name="ck_tool_grant_calls"),
        sa.CheckConstraint("state IN ('active','revoked')", name="ck_tool_grant_state"))
    op.create_index("ix_tool_grants_workspace_id", "tool_grants", ["workspace_id"])
    op.create_index("ix_tool_grants_agent_id", "tool_grants", ["agent_id"])
    op.create_table("tool_invocations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("grant_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("tool_key", sa.String(80), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=False),
        sa.Column("result_sha256", sa.String(64), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_tool_invocation_request"),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"],
                                ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_tool_invocation_run_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "grant_id"],
                                ["tool_grants.workspace_id", "tool_grants.id"],
                                name="fk_tool_invocation_grant_scope"),
        sa.CheckConstraint("state IN ('completed')", name="ck_tool_invocation_state"))
    op.create_index("ix_tool_invocations_workspace_id", "tool_invocations", ["workspace_id"])
    op.create_index("ix_tool_invocations_run_id", "tool_invocations", ["run_id"])
    op.create_index("ix_tool_invocations_grant_id", "tool_invocations", ["grant_id"])


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM tool_grants LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while scoped tool grants exist")
    op.drop_index("ix_tool_invocations_grant_id", table_name="tool_invocations")
    op.drop_index("ix_tool_invocations_run_id", table_name="tool_invocations")
    op.drop_index("ix_tool_invocations_workspace_id", table_name="tool_invocations")
    op.drop_table("tool_invocations")
    op.drop_index("ix_tool_grants_agent_id", table_name="tool_grants")
    op.drop_index("ix_tool_grants_workspace_id", table_name="tool_grants")
    op.drop_table("tool_grants")
