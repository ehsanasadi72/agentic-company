"""Native routine template definitions; no scheduler or execution authority."""
from alembic import op
import sqlalchemy as sa

revision = "0122_routine_contract"
down_revision = "0121_config_changes"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("routines",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("latest_version", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_routine_scope"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_routine_workspace"),
        sa.CheckConstraint("generation >= 1 AND latest_version >= 1", name="ck_routine_generation"),
        sa.CheckConstraint("state IN ('draft', 'reviewed', 'changes_required', 'paused', 'archived')", name="ck_routine_state"))
    op.create_index("ix_routines_workspace_id", "routines", ["workspace_id"])
    op.create_table("routine_versions",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("routine_id", sa.String(36), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("content_json", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("author", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"], name="fk_routine_version_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "agent_id"], ["organization_agents.workspace_id", "organization_agents.id"], name="fk_routine_version_agent"),
        sa.CheckConstraint("version >= 1", name="ck_routine_version"))
    op.create_table("routine_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("routine_id", sa.String(36), nullable=False),
        sa.Column("routine_version", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("version_sha256", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("authority", sa.String(24), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("note", sa.String(1000)),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_routine_event_request"),
        sa.UniqueConstraint("workspace_id", "routine_id", "generation", name="uq_routine_event_generation"),
        sa.ForeignKeyConstraint(["workspace_id", "routine_id", "routine_version"],
                                ["routine_versions.workspace_id", "routine_versions.routine_id", "routine_versions.version"], name="fk_routine_event_version"),
        sa.CheckConstraint("generation >= 1", name="ck_routine_event_generation"),
        sa.CheckConstraint("kind IN ('create', 'revise', 'accept', 'changes_required', 'pause', 'archive')", name="ck_routine_event_kind"),
        sa.CheckConstraint("authority IN ('owner', 'human_reviewer', 'local_confirmation')", name="ck_routine_event_authority"))


def downgrade():
    for table in ("routine_events", "routine_versions", "routines"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard recorded routine history")
    op.drop_table("routine_events")
    op.drop_table("routine_versions")
    op.drop_index("ix_routines_workspace_id", table_name="routines")
    op.drop_table("routines")
