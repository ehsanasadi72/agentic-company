"""Pin explicitly selected reference claims and preview digest on a model Run."""
from alembic import op
import sqlalchemy as sa

revision = "run_pinned_references"
down_revision = "knowledge_chunks_v1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("reference_claims_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("reference_preview_sha256", sa.String(64), nullable=True))
        batch.create_check_constraint("ck_model_run_reference_pair",
            "(reference_claims_json IS NULL AND reference_preview_sha256 IS NULL) OR "
            "(reference_claims_json IS NOT NULL AND reference_preview_sha256 IS NOT NULL)")


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM model_runs WHERE reference_claims_json IS NOT NULL "
                                  "OR reference_preview_sha256 IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model Runs pin selected references")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("ck_model_run_reference_pair", type_="check")
        batch.drop_column("reference_preview_sha256")
        batch.drop_column("reference_claims_json")
