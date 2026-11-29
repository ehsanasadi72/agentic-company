"""Persist human-requested plan revision inputs and immutable outcomes."""
from alembic import op
import sqlalchemy as sa

revision = "mission_plan_revisions"
down_revision = "scoped_read_tools"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("mission_plan_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("requested_by_principal_id", sa.String(64), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("source_json", sa.Text(), nullable=False),
        sa.Column("answers_json", sa.Text(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("result_json", sa.Text()),
        sa.Column("result_sha256", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_plan_revision_request"),
        sa.UniqueConstraint("mission_id", "number", name="uq_plan_revision_number"),
        sa.ForeignKeyConstraint(["mission_id"], ["missions.id"], name="fk_plan_revision_mission"),
        sa.CheckConstraint("state IN ('queued','running','completed','failed','interrupted')",
                           name="ck_plan_revision_state"),
        sa.CheckConstraint("(result_json IS NULL AND result_sha256 IS NULL) OR "
                           "(result_json IS NOT NULL AND result_sha256 IS NOT NULL)",
                           name="ck_plan_revision_result_pair"))
    op.create_index("ix_mission_plan_revisions_workspace_id", "mission_plan_revisions", ["workspace_id"])
    op.create_index("ix_mission_plan_revisions_mission_id", "mission_plan_revisions", ["mission_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM mission_plan_revisions LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while plan revisions exist")
    op.drop_index("ix_mission_plan_revisions_mission_id", table_name="mission_plan_revisions")
    op.drop_index("ix_mission_plan_revisions_workspace_id", table_name="mission_plan_revisions")
    op.drop_table("mission_plan_revisions")
