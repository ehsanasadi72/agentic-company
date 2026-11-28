"""Link private conversation turns to reserved model runs without dispatching."""
from alembic import op
import sqlalchemy as sa

revision = "conversation_run_link"
down_revision = "manual_task_progress"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("conversation_turns") as batch:
        batch.add_column(sa.Column("run_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_turn_run", "model_runs", ["run_id"], ["id"])
        batch.create_unique_constraint("uq_turn_run", ["run_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM conversation_turns WHERE run_id IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while conversation turns are linked to runs")
    with op.batch_alter_table("conversation_turns") as batch:
        batch.drop_constraint("uq_turn_run", type_="unique")
        batch.drop_constraint("fk_turn_run", type_="foreignkey")
        batch.drop_column("run_id")
