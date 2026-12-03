"""Pin queued file replacements to an exact existing knowledge source version."""
from alembic import op
import sqlalchemy as sa

revision = "knowledge_import_replacement"
down_revision = "work_discussion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("knowledge_import_jobs") as batch:
        batch.add_column(sa.Column("target_source_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("expected_source_version", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("result_revision", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_knowledge_import_target_scope", "knowledge_sources",
                                 ["workspace_id", "target_source_id"], ["workspace_id", "id"])
        batch.create_check_constraint("ck_knowledge_import_target_pair",
            "(target_source_id IS NULL AND expected_source_version IS NULL) OR "
            "(target_source_id IS NOT NULL AND expected_source_version IS NOT NULL AND expected_source_version >= 1)")
        batch.create_check_constraint("ck_knowledge_import_result_revision",
                                      "result_revision IS NULL OR result_revision >= 1")


def downgrade() -> None:
    jobs = sa.table("knowledge_import_jobs", sa.column("target_source_id", sa.String(36)))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(jobs).where(jobs.c.target_source_id.is_not(None))):
        raise RuntimeError("Cannot discard recorded source replacement provenance")
    with op.batch_alter_table("knowledge_import_jobs") as batch:
        batch.drop_constraint("ck_knowledge_import_result_revision", type_="check")
        batch.drop_constraint("ck_knowledge_import_target_pair", type_="check")
        batch.drop_constraint("fk_knowledge_import_target_scope", type_="foreignkey")
        batch.drop_column("result_revision")
        batch.drop_column("expected_source_version")
        batch.drop_column("target_source_id")
