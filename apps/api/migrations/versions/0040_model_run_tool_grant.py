"""Pin the human-selected read grant on a priced model Run."""
from alembic import op
import sqlalchemy as sa

revision = "model_run_tool_grant"
down_revision = "process_role_lock_columns"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("tool_grant_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("usage_steps_json", sa.Text(), nullable=True))
        batch.create_foreign_key("fk_model_run_tool_grant_scope", "tool_grants",
                                 ["workspace_id", "tool_grant_id"], ["workspace_id", "id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_runs WHERE tool_grant_id IS NOT NULL "
                                     "OR usage_steps_json IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model Runs contain tool or step receipts")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("fk_model_run_tool_grant_scope", type_="foreignkey")
        batch.drop_column("usage_steps_json")
        batch.drop_column("tool_grant_id")
