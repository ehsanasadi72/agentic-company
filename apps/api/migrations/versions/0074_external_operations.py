"""Scoped external operations and readback receipts."""
from alembic import op
import sqlalchemy as sa


revision = "external_operations"
down_revision = "model_run_calls"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("site_environments") as batch:
        batch.create_unique_constraint("uq_site_environment_scope", ["workspace_id", "site_id", "id"])
    op.create_table(
        "external_operations",
        sa.Column("id", sa.String(36), primary_key=True),
        *(sa.Column(name, sa.String(36), nullable=False) for name in
          ("workspace_id", "project_id", "site_id", "environment_id", "resource_id", "request_id")),
        *(sa.Column(name, sa.Integer(), nullable=False) for name in
          ("site_version", "environment_version", "tool_version", "expected_revision", "proposer_version",
           "version", "reconcile_attempts")),
        sa.Column("origin", sa.String(253), nullable=False),
        sa.Column("tool_key", sa.String(48), nullable=False),
        sa.Column("label", sa.String(160), nullable=False),
        sa.Column("proposal_sha256", sa.String(64), nullable=False),
        sa.Column("proposer", sa.String(64), nullable=False),
        sa.Column("reviewer", sa.String(64)),
        sa.Column("reviewer_version", sa.Integer()),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("error_code", sa.String(48)),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("next_check_at", sa.DateTime(timezone=True)),
        sa.Column("applied_revision", sa.Integer()),
        sa.Column("observed_revision", sa.Integer()),
        sa.Column("receipt_sha256", sa.String(64)),
        sa.Column("observed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_external_operation_request"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_external_operation_project"),
        sa.ForeignKeyConstraint(["workspace_id", "site_id"], ["workspace_sites.workspace_id", "workspace_sites.id"],
                                name="fk_external_operation_site"),
        sa.ForeignKeyConstraint(["workspace_id", "site_id", "environment_id"],
                                ["site_environments.workspace_id", "site_environments.site_id", "site_environments.id"],
                                name="fk_external_operation_environment"),
        sa.CheckConstraint("state IN ('proposed','queued','dispatching','verified','blocked','unknown')",
                           name="ck_external_operation_state"),
        sa.CheckConstraint("reconcile_attempts BETWEEN 0 AND 4", name="ck_external_operation_reconcile_limit"),
    )
    op.create_index("ix_external_operation_work", "external_operations", ["state", "next_check_at", "created_at"])
    op.create_index("ix_external_operation_project_cursor", "external_operations", ["workspace_id", "project_id", "id"])


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM external_operations LIMIT 1").first():
        raise RuntimeError("Cannot downgrade while external operation evidence exists")
    op.drop_table("external_operations")
    with op.batch_alter_table("site_environments") as batch:
        batch.drop_constraint("uq_site_environment_scope", type_="unique")
