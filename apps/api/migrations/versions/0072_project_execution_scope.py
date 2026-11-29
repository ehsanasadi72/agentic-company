"""Pin Project execution, targets, membership and per-Project consumption."""

from alembic import op
import sqlalchemy as sa

revision = "project_execution_scope"
down_revision = "site_registry"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("security_workspace_members", sa.Column("worker_lock", sa.Integer(), nullable=False, server_default="0"))
    op.create_table(
        "project_executors",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_project_executor_project_scope"),
    )
    op.create_table(
        "project_checkouts",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("checkout_id", sa.String(36), primary_key=True),
        sa.Column("revision_sha", sa.String(64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_project_checkout_project_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "checkout_id"], ["repository_checkouts.workspace_id", "repository_checkouts.id"],
                                name="fk_project_checkout_checkout_scope"),
    )
    op.create_index("ix_project_checkouts_workspace_checkout", "project_checkouts", ["workspace_id", "checkout_id"])
    op.create_table(
        "project_conversations",
        sa.Column("conversation_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("checkout_id", sa.String(36)),
        sa.Column("checkout_version", sa.Integer()),
        sa.Column("checkout_revision_sha", sa.String(64)),
        sa.UniqueConstraint("workspace_id", "conversation_id", name="uq_project_conversation_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id"], ["conversations.workspace_id", "conversations.id"],
                                name="fk_project_conversation_conversation_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_project_conversation_project_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id", "checkout_id"],
                                ["project_checkouts.workspace_id", "project_checkouts.project_id", "project_checkouts.checkout_id"],
                                name="fk_project_conversation_checkout_scope"),
        sa.CheckConstraint("(checkout_id IS NULL AND checkout_version IS NULL AND checkout_revision_sha IS NULL) OR "
                           "(checkout_id IS NOT NULL AND checkout_version IS NOT NULL AND checkout_revision_sha IS NOT NULL)",
                           name="ck_project_conversation_checkout_pair"),
    )
    op.create_table(
        "project_model_runs",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("executor_version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_project_run_model_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id"],
                                ["project_conversations.workspace_id", "project_conversations.conversation_id"],
                                name="fk_project_run_conversation_scope"),
    )
    op.create_table(
        "project_model_budgets",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("limit_microusd", sa.BigInteger(), nullable=False),
        sa.Column("reserved_microusd", sa.BigInteger(), nullable=False),
        sa.Column("spent_microusd", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_project_budget_project_scope"),
        sa.CheckConstraint("limit_microusd >= 0 AND reserved_microusd >= 0 AND spent_microusd >= 0",
                           name="ck_project_budget_nonnegative"),
    )


def downgrade():
    tables = ("project_model_budgets", "project_model_runs", "project_conversations",
              "project_checkouts", "project_executors")
    for table in tables:
        if op.get_bind().execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade while application data exists for Project execution")
    for table in tables:
        op.drop_table(table)
    with op.batch_alter_table("security_workspace_members") as batch:
        batch.drop_column("worker_lock")
