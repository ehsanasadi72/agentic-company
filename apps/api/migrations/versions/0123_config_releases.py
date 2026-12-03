"""Reviewed releases, validation channel history and actual run admission pins."""
from alembic import op
import sqlalchemy as sa

revision = "0123_config_releases"
down_revision = "0122_routine_contract"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workspace_config_releases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("tag", sa.String(80), nullable=False),
        sa.Column("commit_id", sa.String(36), nullable=False),
        sa.Column("change_id", sa.String(36), nullable=False),
        sa.Column("manifest_json", sa.Text(), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_config_release_scope"),
        sa.UniqueConstraint("workspace_id", "tag", name="uq_config_release_tag"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_config_release_request"),
        sa.ForeignKeyConstraint(["workspace_id", "commit_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "change_id"], ["workspace_config_changes.workspace_id", "workspace_config_changes.id"]))
    op.create_table("workspace_config_channel_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("release_id", sa.String(36), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "channel", "generation", name="uq_config_channel_generation"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_config_channel_request"),
        sa.ForeignKeyConstraint(["workspace_id", "release_id"], ["workspace_config_releases.workspace_id", "workspace_config_releases.id"]),
        sa.CheckConstraint("generation >= 1 AND channel IN ('sandbox', 'staging')", name="ck_config_channel_selection"))
    op.create_table("native_run_configuration_pins",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("content_json", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"]))


def downgrade():
    for table in ("native_run_configuration_pins", "workspace_config_channel_events", "workspace_config_releases"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard recorded configuration provenance")
    for table in ("native_run_configuration_pins", "workspace_config_channel_events", "workspace_config_releases"):
        op.drop_table(table)
