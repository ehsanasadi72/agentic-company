"""Store versioned, Project-scoped proposals for future plans."""
from alembic import op
import sqlalchemy as sa

revision = "process_improvements"
down_revision = "knowledge_improvements"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "process_improvements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("test_revision_sha256", sa.String(64), nullable=False),
        sa.Column("evidence_sha256", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("proposed_change", sa.Text(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_process_improvement_project"),
        sa.UniqueConstraint("workspace_id", "project_id", "test_revision_sha256", "version",
                            name="uq_process_improvement_version"),
        sa.UniqueConstraint("workspace_id", "project_id", "evidence_sha256", name="uq_process_improvement_evidence"),
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM process_improvements LIMIT 1")):
        raise RuntimeError("Process improvement proposals exist. Restore a matching backup before downgrading.")
    op.drop_table("process_improvements")
