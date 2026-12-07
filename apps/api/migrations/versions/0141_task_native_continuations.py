"""Retain one immutable checkpoint continuation per native Task attempt."""
from alembic import op
import sqlalchemy as sa

revision = "0141_task_native_continuations"
down_revision = "0140_task_native_admissions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mission_task_native_continuations",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("root_run_id", sa.String(36), nullable=False),
        sa.Column("parent_run_version", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("quote_sha256", sa.String(64), nullable=False),
        sa.Column("checkpoint_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("root_run_id", name="uq_native_task_cont_root"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_native_task_cont_request"),
        sa.ForeignKeyConstraint(["root_run_id"], ["mission_task_native_admissions.run_id"],
                                name="fk_native_task_cont_admission"),
        sa.ForeignKeyConstraint(["workspace_id", "root_run_id"], ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_native_task_cont_parent"),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_native_task_cont_run"),
        sa.CheckConstraint("root_run_id <> run_id AND parent_run_version >= 2",
                           name="ck_native_task_cont_lineage"),
    )
    op.create_index("ix_mission_task_native_continuations_workspace_id",
                    "mission_task_native_continuations", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM mission_task_native_continuations LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard native Task continuation history")
    op.drop_index("ix_mission_task_native_continuations_workspace_id", table_name="mission_task_native_continuations")
    op.drop_table("mission_task_native_continuations")
