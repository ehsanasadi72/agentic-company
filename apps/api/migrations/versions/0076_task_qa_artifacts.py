"""Archive task QA inputs and record patch participants for independent review."""
from alembic import op
import sqlalchemy as sa


revision = "task_qa_artifacts"
down_revision = "goal_schedules"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("mission_patch_drafts", sa.Column("requested_by_principal_id", sa.String(64)))
    op.add_column("mission_patch_drafts", sa.Column("accepted_by_principal_id", sa.String(64)))
    with op.batch_alter_table("task_qa_recipe_pins") as batch:
        batch.add_column(sa.Column("artifact_size_bytes", sa.Integer()))
        batch.add_column(sa.Column("artifact_archive", sa.LargeBinary()))
        batch.create_check_constraint(
            "ck_task_qa_artifact_archive",
            "(artifact_archive IS NULL) = (artifact_size_bytes IS NULL) AND "
            "(artifact_size_bytes IS NULL OR artifact_size_bytes BETWEEN 1 AND 2097152)",
        )


def downgrade():
    db = op.get_bind()
    if (db.exec_driver_sql("SELECT 1 FROM task_qa_recipe_pins WHERE artifact_archive IS NOT NULL LIMIT 1").first()
            or db.exec_driver_sql("SELECT 1 FROM mission_patch_drafts WHERE requested_by_principal_id IS NOT NULL "
                                   "OR accepted_by_principal_id IS NOT NULL LIMIT 1").first()):
        raise RuntimeError("Cannot downgrade while QA archives or authenticated patch participants exist")
    with op.batch_alter_table("task_qa_recipe_pins") as batch:
        batch.drop_constraint("ck_task_qa_artifact_archive", type_="check")
        batch.drop_column("artifact_archive")
        batch.drop_column("artifact_size_bytes")
    op.drop_column("mission_patch_drafts", "accepted_by_principal_id")
    op.drop_column("mission_patch_drafts", "requested_by_principal_id")
