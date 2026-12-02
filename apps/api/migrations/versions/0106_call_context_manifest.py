"""Record bounded context provenance at the existing model-call send fence."""
from alembic import op
import sqlalchemy as sa

revision = "call_context_manifest"
down_revision = "workspace_invitations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("model_run_calls") as batch:
        batch.add_column(sa.Column("context_manifest_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("context_manifest_sha256", sa.String(64), nullable=True))
        batch.create_check_constraint(
            "ck_model_call_context_pair",
            "(context_manifest_json IS NULL) = (context_manifest_sha256 IS NULL)",
        )


def downgrade() -> None:
    calls = sa.table("model_run_calls", sa.column("context_manifest_json", sa.Text()))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(calls).where(
            calls.c.context_manifest_json.is_not(None))):
        raise RuntimeError("Cannot discard recorded model-call context manifests")
    with op.batch_alter_table("model_run_calls") as batch:
        batch.drop_constraint("ck_model_call_context_pair", type_="check")
        batch.drop_column("context_manifest_sha256")
        batch.drop_column("context_manifest_json")
