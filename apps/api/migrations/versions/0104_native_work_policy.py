"""Pin opt-in native read work envelopes without rewriting legacy Runs."""
from alembic import op
import sqlalchemy as sa

revision = "native_work_policy"
down_revision = "browser_session_inventory"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("native_policy_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("native_policy_sha256", sa.String(64), nullable=True))
        batch.create_check_constraint(
            "ck_model_run_native_policy_pair",
            "(native_policy_json IS NULL) = (native_policy_sha256 IS NULL)",
        )


def downgrade() -> None:
    runs = sa.table("model_runs", sa.column("native_policy_json", sa.Text()))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(runs).where(
            runs.c.native_policy_json.is_not(None))):
        raise RuntimeError("Cannot discard recorded native work policies")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("ck_model_run_native_policy_pair", type_="check")
        batch.drop_column("native_policy_sha256")
        batch.drop_column("native_policy_json")
