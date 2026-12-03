"""Routine occurrence intents and private presentation preferences."""
from alembic import op
import sqlalchemy as sa

revision = "0124_routine_occurrences"
down_revision = "0123_config_releases"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("routine_occurrences",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("routine_id", sa.String(36), nullable=False),
        sa.Column("routine_version", sa.Integer(), nullable=False),
        sa.Column("routine_generation", sa.Integer(), nullable=False),
        sa.Column("version_sha256", sa.String(64), nullable=False),
        sa.Column("source", sa.String(96), nullable=False),
        sa.Column("event_id", sa.String(128), nullable=False),
        sa.Column("payload_sha256", sa.String(64), nullable=False),
        sa.Column("trigger_kind", sa.String(16), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "source", "event_id", name="uq_routine_occurrence_event"),
        sa.ForeignKeyConstraint(["workspace_id", "routine_id", "routine_version"],
            ["routine_versions.workspace_id", "routine_versions.routine_id", "routine_versions.version"]),
        sa.CheckConstraint("trigger_kind IN ('schedule', 'event')", name="ck_routine_occurrence_trigger"))
    op.create_table("attention_preference_events",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("generation", sa.Integer(), primary_key=True),
        sa.Column("show_optional", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.CheckConstraint("generation >= 1", name="ck_attention_pref_generation"))
    op.create_table("routine_attention_reads",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("routine_id", sa.String(36), primary_key=True),
        sa.Column("cue", sa.String(64), primary_key=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"]))


def downgrade():
    for table in ("routine_attention_reads", "attention_preference_events", "routine_occurrences"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard recorded routine occurrence/attention history")
    for table in ("routine_attention_reads", "attention_preference_events", "routine_occurrences"):
        op.drop_table(table)
