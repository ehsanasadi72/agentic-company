"""Native candidate evaluation definitions and immutable evidence."""
from alembic import op
import sqlalchemy as sa

revision = "0129_native_evaluations"
down_revision = "0128_interop_provenance"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("native_eval_suites",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("author", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("definition_json", sa.Text(), nullable=False),
        sa.Column("definition_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_native_eval_suite_scope"),
        sa.UniqueConstraint("workspace_id", "name", "version", name="uq_native_eval_suite_version"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_suite_request"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]))
    op.create_index("ix_native_eval_suites_workspace_id", "native_eval_suites", ["workspace_id"])
    op.create_table("native_eval_suite_reviews",
        sa.Column("suite_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("reviewer", sa.String(64), nullable=False),
        sa.Column("authority", sa.String(24), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("definition_sha256", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "suite_id"], ["native_eval_suites.workspace_id", "native_eval_suites.id"]),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_suite_review_request"))
    op.create_table("native_eval_suite_stops",
        sa.Column("suite_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("definition_sha256", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "suite_id"], ["native_eval_suites.workspace_id", "native_eval_suites.id"]))
    op.create_table("native_eval_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("change_id", sa.String(36), nullable=False),
        sa.Column("suite_id", sa.String(36), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("receipt_json", sa.Text(), nullable=False),
        sa.Column("receipt_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_native_eval_run_scope"),
        sa.UniqueConstraint("workspace_id", "change_id", name="uq_native_eval_change_binding"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_run_request"),
        sa.ForeignKeyConstraint(["workspace_id", "suite_id"], ["native_eval_suites.workspace_id", "native_eval_suites.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "change_id"], ["workspace_config_changes.workspace_id", "workspace_config_changes.id"]))
    op.create_index("ix_native_eval_runs_workspace_id", "native_eval_runs", ["workspace_id"])
    op.create_table("native_eval_run_reviews",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("reviewer", sa.String(64), nullable=False),
        sa.Column("authority", sa.String(24), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("receipt_sha256", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["native_eval_runs.workspace_id", "native_eval_runs.id"]),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_run_review_request"))


def downgrade():
    tables = ("native_eval_run_reviews", "native_eval_runs", "native_eval_suite_stops",
              "native_eval_suite_reviews", "native_eval_suites")
    for table in tables:
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard native evaluation provenance")
    for table in tables:
        if table in ("native_eval_runs", "native_eval_suites"):
            op.drop_index("ix_" + table + "_workspace_id", table_name=table)
        op.drop_table(table)
