"""Immutable interop import, native grant provenance and pull outbox."""
from alembic import op
import sqlalchemy as sa

revision = "0128_interop_provenance"
down_revision = "0127_a2a_observations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("interop_read_operations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("preview_sha256", sa.String(64), nullable=False),
        sa.Column("preview_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_interop_operation_scope"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_interop_operation_request"),
        sa.UniqueConstraint("workspace_id", "preview_sha256", name="uq_interop_operation_preview"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]))
    op.create_index("ix_interop_read_operations_workspace_id", "interop_read_operations", ["workspace_id"])
    op.create_table("interop_read_grants",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("grant_id", sa.String(36), primary_key=True),
        sa.Column("operation_id", sa.String(36), nullable=False),
        sa.Column("preview_sha256", sa.String(64), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "grant_id"], ["tool_grants.workspace_id", "tool_grants.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "operation_id"],
                                ["interop_read_operations.workspace_id", "interop_read_operations.id"]))
    op.create_table("interop_event_outbox",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("event_json", sa.Text(), nullable=False),
        sa.Column("event_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_interop_event_scope"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.ForeignKeyConstraint(["id"], ["routine_occurrences.id"]))
    op.create_index("ix_interop_event_outbox_workspace_id", "interop_event_outbox", ["workspace_id"])
    op.create_table("interop_event_acks",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("event_id", sa.String(36), primary_key=True),
        sa.Column("consumer", sa.String(64), primary_key=True),
        sa.Column("event_sha256", sa.String(64), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "event_id"],
                                ["interop_event_outbox.workspace_id", "interop_event_outbox.id"]))


def downgrade():
    for table in ("interop_event_acks", "interop_event_outbox", "interop_read_grants", "interop_read_operations"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard interop provenance")
    op.drop_table("interop_event_acks")
    op.drop_index("ix_interop_event_outbox_workspace_id", table_name="interop_event_outbox")
    op.drop_table("interop_event_outbox")
    op.drop_table("interop_read_grants")
    op.drop_index("ix_interop_read_operations_workspace_id", table_name="interop_read_operations")
    op.drop_table("interop_read_operations")
