"""Bind one verified child return to one parent Task consultation."""
from alembic import op
import sqlalchemy as sa

revision = "task_return_consultations"
down_revision = "model_unknown_closures"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("mission_task_consultations") as batch:
        batch.add_column(sa.Column("delegation_return_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_task_consultation_return", "mission_task_delegation_returns",
                                 ["delegation_return_id"], ["collaboration_id"])
        batch.create_unique_constraint("uq_task_consultation_return", ["delegation_return_id"])


def downgrade():
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM mission_task_consultations WHERE delegation_return_id IS NOT NULL LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while Task consultations use child returns")
    with op.batch_alter_table("mission_task_consultations") as batch:
        batch.drop_constraint("uq_task_consultation_return", type_="unique")
        batch.drop_constraint("fk_task_consultation_return", type_="foreignkey")
        batch.drop_column("delegation_return_id")
