"""Store external work evidence alongside the Mission Task workflow."""
from alembic import op
import sqlalchemy as sa

revision = "mission_task_work_reports"
down_revision = "repair_coordination_consent"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mission_task_work_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("submitted_by", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("plan_sha256", sa.String(64), nullable=False),
        sa.Column("task_version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("summary", sa.String(1800), nullable=False),
        sa.Column("source_revision", sa.String(64), nullable=True),
        sa.Column("artifact_id", sa.String(36), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                                ["mission_tasks.workspace_id", "mission_tasks.mission_id", "mission_tasks.id"],
                                name="fk_work_report_task_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "artifact_id"],
                                ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                                name="fk_work_report_artifact_scope"),
        sa.UniqueConstraint("task_id", "submitted_by", "request_key", name="uq_task_work_report_request"),
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM mission_task_work_reports LIMIT 1")):
        raise RuntimeError("Task work reports exist. Restore a matching backup before downgrading.")
    op.drop_table("mission_task_work_reports")
