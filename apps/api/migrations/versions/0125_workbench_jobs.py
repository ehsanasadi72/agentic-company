"""Immutable operator-run Workbench job and signed result."""
from alembic import op
import sqlalchemy as sa

revision = "0125_workbench_jobs"
down_revision = "0124_routine_occurrences"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workbench_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("grant_id", sa.String(36), nullable=False),
        sa.Column("grant_version", sa.Integer(), nullable=False),
        sa.Column("artifact_id", sa.String(36), nullable=False),
        sa.Column("manifest_json", sa.Text(), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_workbench_job_scope"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_workbench_job_request"),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "grant_id"], ["tool_grants.workspace_id", "tool_grants.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "artifact_id"], ["managed_artifacts.workspace_id", "managed_artifacts.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id"], ["conversations.workspace_id", "conversations.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"]))
    op.create_index("ix_workbench_jobs_workspace_id", "workbench_jobs", ["workspace_id"])
    op.create_index("ix_workbench_jobs_run_id", "workbench_jobs", ["run_id"])
    op.create_table("workbench_job_results",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), primary_key=True),
        sa.Column("receipt_json", sa.Text(), nullable=False),
        sa.Column("receipt_sha256", sa.String(64), nullable=False),
        sa.Column("signature_b64", sa.String(88), nullable=False),
        sa.Column("artifact", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "job_id"], ["workbench_jobs.workspace_id", "workbench_jobs.id"]))


def downgrade():
    for table in ("workbench_job_results", "workbench_jobs"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard recorded Workbench provenance")
    op.drop_table("workbench_job_results")
    op.drop_index("ix_workbench_jobs_run_id", table_name="workbench_jobs")
    op.drop_index("ix_workbench_jobs_workspace_id", table_name="workbench_jobs")
    op.drop_table("workbench_jobs")
