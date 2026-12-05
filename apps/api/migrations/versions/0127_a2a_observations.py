"""Bounded API-only immutable A2A observation quarantine."""
from alembic import op
import sqlalchemy as sa

revision = "0127_a2a_observations"
down_revision = "0126_registry_skill_packages"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("a2a_observations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("peer", sa.String(64), nullable=False),
        sa.Column("peer_sha256", sa.String(64), nullable=False),
        sa.Column("remote_state", sa.String(24), nullable=False),
        sa.Column("response_sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("artifact_count", sa.Integer(), nullable=False),
        sa.Column("response_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_a2a_observation_request"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"]),
        sa.CheckConstraint("size_bytes > 0 AND size_bytes <= 65536", name="ck_a2a_observation_size"))
    op.create_index("ix_a2a_observations_workspace_id", "a2a_observations", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM a2a_observations LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard quarantined A2A provenance")
    op.drop_index("ix_a2a_observations_workspace_id", table_name="a2a_observations")
    op.drop_table("a2a_observations")
